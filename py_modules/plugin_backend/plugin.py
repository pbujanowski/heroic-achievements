import asyncio
import os
from typing import Optional, TextIO

import decky
from plugin_backend import comet
from plugin_backend.gog_api import GOGAchievementService
from plugin_backend.heroic_library import find_game_title
from plugin_backend.heroic_state import find_running_gog_client_id
from plugin_backend.models import (
    AchievementCache,
    AchievementEventPayload,
    AchievementMetadata,
)

ACHIEVEMENT_EVENT_NAME = "gog_achievement"
COMET_LOG_POLL_INTERVAL_SECONDS = 0.4
COMET_LOG_RETRY_INTERVAL_SECONDS = 2.0
ACTIVE_GAME_POLL_INTERVAL_SECONDS = 2.0
PLUGIN_LOG_NAME = "Heroic Achievements"


class Plugin:
    def __init__(self) -> None:
        self.gog_api = GOGAchievementService(decky.logger)
        self.monitoring_task: Optional[asyncio.Task] = None
        self.running = False
        self.active_log_path: Optional[str] = None
        self.current_client_id: Optional[str] = None

    @property
    def achievements_cache(self) -> AchievementCache:
        return self.gog_api.achievements_cache

    async def _main(self) -> None:
        if self.monitoring_task and not self.monitoring_task.done():
            self.monitoring_task.cancel()
            await asyncio.gather(self.monitoring_task, return_exceptions=True)
        self.running = True
        self.current_client_id = None
        self.monitoring_task = asyncio.create_task(self.watch_comet_log())
        decky.logger.info("%s watcher started.", PLUGIN_LOG_NAME)

    async def _unload(self) -> None:
        self.running = False
        if self.monitoring_task and not self.monitoring_task.done():
            self.monitoring_task.cancel()
            await asyncio.gather(self.monitoring_task, return_exceptions=True)
        self.monitoring_task = None
        self.active_log_path = None
        self.current_client_id = None
        decky.logger.info("%s watcher stopped.", PLUGIN_LOG_NAME)

    async def get_status(self) -> dict[str, object]:
        found_logs = [path for path in comet.COMET_LOG_PATHS if os.path.exists(path)]
        task = self.monitoring_task
        watcher_running = bool(self.running and task and not task.done())
        return {
            "running": watcher_running,
            "active_log": self.active_log_path if watcher_running else None,
            "active_client_id": self.current_client_id if watcher_running else None,
            "configured_files": found_logs,
        }

    def _find_latest_comet_log(self) -> Optional[str]:
        return comet.find_latest_comet_log()

    def _extract_last_client_id(self, log_path: str) -> Optional[str]:
        return comet.extract_last_client_id(log_path, decky.logger)

    def _find_running_gog_client_id(self) -> Optional[str]:
        return find_running_gog_client_id()

    def _find_game_title(self, client_id: Optional[str]) -> Optional[str]:
        return find_game_title(client_id, logger=decky.logger)

    def _update_active_game(self) -> Optional[str]:
        active_client_id = self._find_running_gog_client_id()
        if active_client_id != self.current_client_id:
            self.current_client_id = active_client_id
            if active_client_id:
                decky.logger.info(
                    f"Detected active GOG game client_id: {active_client_id}"
                )
            else:
                decky.logger.info("No active GOG game process detected.")
        return active_client_id

    def get_achievement_metadata(
        self,
        client_id: Optional[str],
        ach_key: str,
        fallback_name: str,
    ) -> AchievementMetadata:
        return self.gog_api.get_achievement_metadata(client_id, ach_key, fallback_name)

    def set_language(self, language: str) -> None:
        self.gog_api.set_language(language)

    async def get_achievements(self) -> dict[str, object]:
        loop = asyncio.get_running_loop()
        client_id = await loop.run_in_executor(None, self._update_active_game)
        if not client_id:
            return {
                "client_id": None,
                "game_title": None,
                "achievements": [],
                "error": "no_active_game",
            }

        game_title, result = await asyncio.gather(
            loop.run_in_executor(None, self._find_game_title, client_id),
            loop.run_in_executor(None, self.gog_api.get_game_achievements, client_id),
        )
        return {
            "client_id": client_id,
            "game_title": game_title,
            "achievements": result["achievements"],
            "error": result["error"],
        }

    async def watch_comet_log(self) -> None:
        current_path: Optional[str] = None
        file_handle: Optional[TextIO] = None
        current_inode: Optional[int] = None
        last_active_game_poll = 0.0

        try:
            while self.running:
                now = asyncio.get_running_loop().time()
                if now - last_active_game_poll >= ACTIVE_GAME_POLL_INTERVAL_SECONDS:
                    last_active_game_poll = now
                    self._update_active_game()

                latest_path = self._find_latest_comet_log()

                if not latest_path:
                    if file_handle:
                        file_handle.close()
                        file_handle = None
                    current_path = None
                    current_inode = None
                    self.active_log_path = None
                    self._update_active_game()
                    await asyncio.sleep(COMET_LOG_RETRY_INTERVAL_SECONDS)
                    continue

                try:
                    stat = os.stat(latest_path)
                    if latest_path != current_path or stat.st_ino != current_inode:
                        if file_handle:
                            file_handle.close()

                        current_path = latest_path
                        current_inode = stat.st_ino
                        self.active_log_path = current_path
                        self._update_active_game()

                        file_handle = open(
                            current_path,
                            "r",
                            encoding="utf-8",
                            errors="ignore",
                        )
                        file_handle.seek(0, os.SEEK_END)
                        decky.logger.info(
                            f"Monitoring Comet log: {current_path} "
                            f"(client_id={self.current_client_id})"
                        )

                    if file_handle is None:
                        await asyncio.sleep(COMET_LOG_POLL_INTERVAL_SECONDS)
                        continue

                    if file_handle.tell() > stat.st_size:
                        file_handle.seek(0, os.SEEK_SET)

                    line = file_handle.readline()
                    if line:
                        client_id, achievement = comet.parse_comet_line(line)
                        if client_id:
                            self.current_client_id = client_id
                            decky.logger.info(
                                f"Detected active GOG game client_id: "
                                f"{self.current_client_id}"
                            )

                        if achievement:
                            decky.logger.info(
                                f"Achievement unlocked: key={achievement.key}, "
                                f"name={achievement.fallback_name}, "
                                f"client_id={self.current_client_id}"
                            )

                            unlock_time = self.gog_api.mark_achievement_unlocked(
                                self.current_client_id, achievement.key
                            )
                            loop = asyncio.get_running_loop()
                            metadata, game_title = await asyncio.gather(
                                loop.run_in_executor(
                                    None,
                                    self.get_achievement_metadata,
                                    self.current_client_id,
                                    achievement.key,
                                    achievement.fallback_name,
                                ),
                                loop.run_in_executor(
                                    None,
                                    self._find_game_title,
                                    self.current_client_id,
                                ),
                            )
                            progress = self.gog_api.get_achievement_progress(
                                self.current_client_id
                            )
                            unlocked_count, total_count = progress or (0, 0)

                            payload: AchievementEventPayload = {
                                "key": achievement.key,
                                "title": metadata["name"],
                                "description": metadata["description"],
                                "icon_url": metadata["icon_url"],
                                "unlock_time": unlock_time,
                                "rarity": metadata["rarity"],
                                "game_title": game_title,
                                "unlocked_count": unlocked_count,
                                "total_count": total_count,
                                "completed": total_count > 0
                                and unlocked_count == total_count,
                            }
                            await decky.emit(ACHIEVEMENT_EVENT_NAME, payload)
                    else:
                        await asyncio.sleep(COMET_LOG_POLL_INTERVAL_SECONDS)

                except OSError as error:
                    decky.logger.error(f"Error reading Comet log: {error}")
                    if file_handle:
                        file_handle.close()
                        file_handle = None
                    current_path = None
                    current_inode = None
                    self.active_log_path = None
                    self.current_client_id = None
                    await asyncio.sleep(COMET_LOG_RETRY_INTERVAL_SECONDS)
        finally:
            if file_handle:
                file_handle.close()
