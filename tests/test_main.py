import asyncio
import importlib
import json
import logging
import os
import sys
import tempfile
import unittest
from io import BytesIO
from types import ModuleType, SimpleNamespace
from unittest.mock import AsyncMock, MagicMock, mock_open, patch

from plugin_backend import comet
from plugin_backend.gog_api import (
    GOG_API_RETRY_COOLDOWN_SECONDS,
    GOGAchievementService,
    iter_auth_entries,
)
from plugin_backend.heroic_library import find_game_title, read_gog_library_titles
from plugin_backend.heroic_state import find_running_gog_client_id

decky_stub = ModuleType("decky")
setattr(decky_stub, "logger", logging.getLogger("test.decky"))
setattr(decky_stub, "emit", AsyncMock())
with patch.dict(sys.modules, {"decky": decky_stub}):
    main = importlib.import_module("main")


class LoaderEntryPointTests(unittest.TestCase):
    def test_main_exports_plugin(self) -> None:
        self.assertEqual(main.Plugin.__module__, "plugin_backend.plugin")


class AuthEntryTests(unittest.TestCase):
    def test_iter_auth_entries_finds_nested_dicts_and_list_items(self) -> None:
        auth_data = {
            "client": {
                "access_token": "token",
                "accounts": [{"userId": "123"}, {"user_id": "456"}],
            }
        }

        entries = list(iter_auth_entries(auth_data))

        self.assertEqual(len(entries), 4)
        self.assertEqual(entries[1]["access_token"], "token")
        self.assertEqual(entries[2]["userId"], "123")
        self.assertEqual(entries[3]["user_id"], "456")

    def test_iter_auth_entries_ignores_non_object_values(self) -> None:
        self.assertEqual(list(iter_auth_entries(["not", "an", "object"])), [])

    def test_reads_credentials_from_supported_nested_auth_fields(self) -> None:
        auth_data = {
            "account": {
                "accessToken": "token",
                "userID": 123,
            }
        }
        with patch("builtins.open", mock_open(read_data=json.dumps(auth_data))):
            with patch("os.path.exists", return_value=True):
                credentials = GOGAchievementService(
                    logging.getLogger("test.gog")
                )._get_heroic_gog_auth()

        self.assertEqual(credentials, ("token", "123"))


class CometLogTests(unittest.TestCase):
    def test_extract_last_client_id_scans_bounded_chunks_from_the_end(self) -> None:
        class BoundedBytesIO(BytesIO):
            def read(self, size: int = -1) -> bytes:
                if size < 0:
                    raise AssertionError("Expected a bounded chunk read")
                return super().read(size)

            def readlines(self, hint: int = -1) -> list[bytes]:
                raise AssertionError("Expected reverse chunk scanning")

        log_file = BoundedBytesIO(
            b"Client identified as 111\nClient identified as 222\n"
        )

        with patch("builtins.open", return_value=log_file):
            with patch(
                "plugin_backend.comet.CLIENT_ID_SCAN_CHUNK_SIZE", 7, create=True
            ):
                client_id = comet.extract_last_client_id("comet.log")

        self.assertEqual(client_id, "222")

    def test_extract_last_client_id_returns_most_recent_match(self) -> None:
        log_path = "comet.log"
        with patch(
            "builtins.open",
            return_value=BytesIO(
                b"Client identified as 111\n"
                b"Unrelated log line\n"
                b"Client identified as 222\n"
            ),
        ):
            client_id = comet.extract_last_client_id(log_path)

        self.assertEqual(client_id, "222")

    def test_extract_last_client_id_returns_none_without_match(self) -> None:
        with patch(
            "builtins.open",
            return_value=BytesIO(b"No game started\n"),
        ):
            client_id = comet.extract_last_client_id("comet.log")

        self.assertIsNone(client_id)

    def test_parse_comet_line_extracts_unlock_and_client_id(self) -> None:
        client_id, achievement = comet.parse_comet_line(
            "Client identified as 123; Unlocking achievement EXAMPLE_1, Example achievement"
        )

        self.assertEqual(client_id, "123")
        self.assertEqual(
            achievement, comet.AchievementUnlock("EXAMPLE_1", "Example achievement")
        )

    def test_find_latest_comet_log_selects_most_recent_existing_path(self) -> None:
        with patch("plugin_backend.comet.os.path.exists", return_value=True):
            with patch("plugin_backend.comet.os.stat"):
                with patch(
                    "plugin_backend.comet.os.path.getmtime",
                    side_effect={"older.log": 1, "newer.log": 2}.get,
                ):
                    latest = comet.find_latest_comet_log(["older.log", "newer.log"])

        self.assertEqual(latest, "newer.log")


class PluginLogWatcherTests(unittest.IsolatedAsyncioTestCase):
    async def test_switching_logs_clears_a_missing_client_id(self) -> None:
        plugin = main.Plugin()
        plugin.running = True
        plugin.current_client_id = "111"
        first_handle = MagicMock()
        first_handle.tell.return_value = 0
        first_handle.readline.return_value = ""
        second_handle = MagicMock()
        second_handle.tell.return_value = 0
        second_handle.readline.return_value = ""
        sleep_calls = 0

        async def stop_after_second_poll(_delay: float) -> None:
            nonlocal sleep_calls
            sleep_calls += 1
            if sleep_calls == 2:
                plugin.running = False

        with patch.object(
            plugin, "_find_latest_comet_log", side_effect=["old.log", "new.log"]
        ):
            with patch.object(
                plugin, "_extract_last_client_id", side_effect=["111", None]
            ):
                with patch(
                    "plugin_backend.plugin.os.stat",
                    side_effect=[
                        SimpleNamespace(st_ino=1, st_size=0),
                        SimpleNamespace(st_ino=2, st_size=0),
                    ],
                ):
                    with patch(
                        "plugin_backend.plugin.open",
                        side_effect=[first_handle, second_handle],
                        create=True,
                    ):
                        with patch(
                            "plugin_backend.plugin.asyncio.sleep",
                            new=stop_after_second_poll,
                        ):
                            await plugin.watch_comet_log()

        self.assertIsNone(plugin.current_client_id)

    async def test_get_status_clears_active_log_when_no_log_is_available(self) -> None:
        plugin = main.Plugin()
        plugin.running = True
        plugin.active_log_path = "comet.log"
        plugin.current_client_id = "123"

        async def stop_after_wait(_delay: float) -> None:
            plugin.running = False

        with patch.object(plugin, "_find_latest_comet_log", return_value=None):
            with patch("plugin_backend.plugin.asyncio.sleep", new=stop_after_wait):
                await plugin.watch_comet_log()

        self.assertIsNone(plugin.active_log_path)
        self.assertIsNone(plugin.current_client_id)

    async def test_get_status_reports_watcher_and_active_log(self) -> None:
        plugin = main.Plugin()
        plugin.running = True
        plugin.active_log_path = "comet.log"
        plugin.current_client_id = "123"
        task = asyncio.create_task(asyncio.sleep(60))
        plugin.monitoring_task = task

        try:
            with patch("plugin_backend.plugin.os.path.exists", return_value=True):
                status = await plugin.get_status()
        finally:
            task.cancel()
            await asyncio.gather(task, return_exceptions=True)

        self.assertEqual(
            status,
            {
                "running": True,
                "active_log": "comet.log",
                "active_client_id": "123",
                "configured_files": list(comet.COMET_LOG_PATHS),
            },
        )

    async def test_retries_open_after_transient_log_error(self) -> None:
        plugin = main.Plugin()
        plugin.running = True
        log_file = mock_open(read_data="").return_value
        log_file.tell.return_value = 0
        log_file.readline.return_value = ""
        open_calls = 0
        sleep_calls = 0

        def open_log(*args: object, **kwargs: object):
            nonlocal open_calls
            open_calls += 1
            if open_calls == 1:
                raise OSError("temporary open failure")
            plugin.running = False
            return log_file

        async def sleep(_delay: float) -> None:
            nonlocal sleep_calls
            sleep_calls += 1
            if sleep_calls == 2:
                plugin.running = False

        with patch.object(plugin, "_find_latest_comet_log", return_value="comet.log"):
            with patch("plugin_backend.plugin.os.stat") as stat:
                stat.return_value = SimpleNamespace(st_ino=1, st_size=0)
                with patch(
                    "plugin_backend.plugin.open", side_effect=open_log, create=True
                ):
                    with patch.object(
                        plugin, "_extract_last_client_id", return_value=None
                    ):
                        with patch(
                            "plugin_backend.plugin.asyncio.sleep",
                            new=sleep,
                        ):
                            await plugin.watch_comet_log()

        self.assertEqual(open_calls, 2)
        self.assertEqual(plugin.active_log_path, "comet.log")

    async def test_get_achievements_without_active_game_returns_clear_state(
        self,
    ) -> None:
        plugin = main.Plugin()
        plugin.current_client_id = "111"
        with patch.object(plugin, "_find_running_gog_client_id", return_value=None):
            result = await plugin.get_achievements()

        self.assertEqual(
            result,
            {
                "client_id": None,
                "game_title": None,
                "achievements": [],
                "error": "no_active_game",
            },
        )

    async def test_get_achievements_uses_active_client_id(self) -> None:
        plugin = main.Plugin()
        plugin.current_client_id = "456"
        service_result = {
            "achievements": [
                {
                    "key": "EXAMPLE",
                    "name": "Example",
                    "description": "",
                    "icon_url": "",
                    "unlocked": True,
                    "unlock_time": "2026-12-01T12:00:00Z",
                    "hidden": False,
                }
            ],
            "error": None,
        }
        with patch.object(plugin, "_find_running_gog_client_id", return_value="456"):
            with patch.object(plugin, "_find_game_title", return_value="Example Game"):
                with patch.object(
                    plugin.gog_api,
                    "get_game_achievements",
                    return_value=service_result,
                ) as get_game_achievements:
                    result = await plugin.get_achievements()

        self.assertEqual(result["client_id"], "456")
        self.assertEqual(result["game_title"], "Example Game")
        self.assertEqual(result["achievements"], service_result["achievements"])
        self.assertIsNone(result["error"])
        get_game_achievements.assert_called_once_with("456")

    async def test_unlock_event_includes_game_context_rarity_and_completion(
        self,
    ) -> None:
        plugin = main.Plugin()
        plugin.running = True
        plugin.current_client_id = "456"
        handle = MagicMock()
        handle.tell.return_value = 0
        lines = iter(
            [
                "Client identified as 456\n",
                "Unlocking achievement FINAL, Final achievement\n",
                "",
            ]
        )
        handle.readline.side_effect = lambda: next(lines)
        sleep_calls = 0

        async def stop_after_wait(_delay: float) -> None:
            nonlocal sleep_calls
            sleep_calls += 1
            plugin.running = False

        metadata = {
            "name": "Final achievement",
            "description": "Finish the game",
            "icon_url": "https://cdn.example/final.png",
            "rarity": 2.5,
        }
        with patch.object(plugin, "_find_latest_comet_log", return_value="comet.log"):
            with patch.object(
                plugin, "_find_running_gog_client_id", return_value="456"
            ):
                with patch.object(
                    plugin, "_find_game_title", return_value="Example Game"
                ):
                    with patch(
                        "plugin_backend.plugin.os.stat",
                        return_value=SimpleNamespace(st_ino=1, st_size=0, st_mtime=0.0),
                    ):
                        with patch(
                            "plugin_backend.plugin.open",
                            return_value=handle,
                            create=True,
                        ):
                            with patch(
                                "plugin_backend.plugin.asyncio.sleep",
                                new=stop_after_wait,
                            ):
                                with patch.object(
                                    plugin.gog_api,
                                    "mark_achievement_unlocked",
                                    return_value="2026-12-28T12:00:00Z",
                                ):
                                    with patch.object(
                                        plugin.gog_api,
                                        "get_achievement_metadata",
                                        return_value=metadata,
                                    ):
                                        with patch.object(
                                            plugin.gog_api,
                                            "get_achievement_progress",
                                            return_value=(5, 5),
                                        ):
                                            with patch.object(
                                                decky_stub,
                                                "emit",
                                                new=AsyncMock(),
                                            ) as emit:
                                                await plugin.watch_comet_log()

        emit.assert_awaited_once_with(
            "gog_achievement",
            {
                "key": "FINAL",
                "title": "Final achievement",
                "description": "Finish the game",
                "icon_url": "https://cdn.example/final.png",
                "unlock_time": "2026-12-28T12:00:00Z",
                "rarity": 2.5,
                "game_title": "Example Game",
                "unlocked_count": 5,
                "total_count": 5,
                "completed": True,
            },
        )


class HeroicStateTests(unittest.TestCase):
    def test_finds_running_gog_game_client_id_from_proc_environ(self) -> None:
        with tempfile.TemporaryDirectory() as proc_root:
            game_pid = os.path.join(proc_root, "321")
            os.makedirs(game_pid)
            with open(os.path.join(game_pid, "environ"), "wb") as environ_file:
                environ_file.write(
                    b"HEROIC_APP_SOURCE=gog\0HEROIC_APP_NAME=1423049311\0"
                )
            with open(os.path.join(game_pid, "cmdline"), "wb") as cmdline_file:
                cmdline_file.write(b"/games/Cyberpunk2077.exe\0")

            self.assertEqual(find_running_gog_client_id(proc_root), "1423049311")

    def test_ignores_non_gog_and_helper_processes(self) -> None:
        with tempfile.TemporaryDirectory() as proc_root:
            epic_pid = os.path.join(proc_root, "10")
            os.makedirs(epic_pid)
            with open(os.path.join(epic_pid, "environ"), "wb") as environ_file:
                environ_file.write(b"HEROIC_APP_SOURCE=epic\0HEROIC_APP_NAME=12345\0")
            comet_pid = os.path.join(proc_root, "11")
            os.makedirs(comet_pid)
            with open(os.path.join(comet_pid, "environ"), "wb") as environ_file:
                environ_file.write(b"HEROIC_APP_SOURCE=gog\0HEROIC_APP_NAME=999\0")
            with open(os.path.join(comet_pid, "cmdline"), "wb") as cmdline_file:
                cmdline_file.write(b"/usr/bin/comet\0")

            self.assertIsNone(find_running_gog_client_id(proc_root))


class HeroicLibraryTests(unittest.TestCase):
    def test_reads_gog_titles_from_cache_and_legacy_library_files(self) -> None:
        with tempfile.TemporaryDirectory() as config_root:
            cache_dir = os.path.join(config_root, "store_cache")
            legacy_dir = os.path.join(config_root, "gog_store")
            os.makedirs(cache_dir)
            os.makedirs(legacy_dir)
            cache_path = os.path.join(cache_dir, "gog_library.json")
            legacy_path = os.path.join(legacy_dir, "library.json")
            with open(cache_path, "w", encoding="utf-8") as cache_file:
                json.dump(
                    {
                        "games": [
                            {"app_name": "1423049311", "title": "Cyberpunk 2077"},
                            {"app_name": "bad", "title": "  "},
                        ]
                    },
                    cache_file,
                )
            with open(legacy_path, "w", encoding="utf-8") as legacy_file:
                json.dump(
                    {
                        "games": [
                            {"appName": 1207658924, "title": "Legacy Game"},
                            {"app_name": "1423049311", "title": "Duplicate"},
                        ]
                    },
                    legacy_file,
                )

            titles = read_gog_library_titles([cache_path, legacy_path])

        self.assertEqual(
            titles,
            {"1423049311": "Cyberpunk 2077", "1207658924": "Legacy Game"},
        )

    def test_find_game_title_returns_none_for_unknown_or_missing_client_id(
        self,
    ) -> None:
        with tempfile.TemporaryDirectory() as config_root:
            path = os.path.join(config_root, "gog_library.json")
            with open(path, "w", encoding="utf-8") as library_file:
                json.dump(
                    {"games": [{"app_name": "123", "title": "Known"}]}, library_file
                )

            self.assertEqual(find_game_title("123", [path]), "Known")
            self.assertIsNone(find_game_title("456", [path]))
            self.assertIsNone(find_game_title(None, [path]))

    def test_malformed_library_file_is_ignored(self) -> None:
        with tempfile.TemporaryDirectory() as config_root:
            broken_path = os.path.join(config_root, "broken.json")
            valid_path = os.path.join(config_root, "valid.json")
            with open(broken_path, "w", encoding="utf-8") as broken_file:
                broken_file.write("{not json")
            with open(valid_path, "w", encoding="utf-8") as valid_file:
                json.dump(
                    {"games": [{"app_name": "123", "title": "Valid"}]}, valid_file
                )

            with self.assertLogs(level="WARNING"):
                titles = read_gog_library_titles([broken_path, valid_path])

        self.assertEqual(titles, {"123": "Valid"})


class GOGAchievementTests(unittest.TestCase):
    def test_achievement_metadata_is_cached_and_missing_key_uses_fallback(self) -> None:
        service = GOGAchievementService(logging.getLogger("test.gog"))
        response = {
            "items": [
                {
                    "achievement_key": "EXAMPLE_1",
                    "name": "Example achievement",
                    "description": "Example description",
                    "image_url_unlocked": "//cdn.example/icon.png",
                    "rarity": 12.46,
                }
            ]
        }
        with patch.object(
            service, "_get_heroic_gog_auth", return_value=("token", "123")
        ):
            with patch.object(service, "_fetch_json", return_value=response) as fetch:
                metadata = service.get_achievement_metadata(
                    "456", "EXAMPLE_1", "Fallback"
                )
                with self.assertLogs("test.gog", level="WARNING"):
                    missing = service.get_achievement_metadata(
                        "456", "MISSING", "Fallback"
                    )

        self.assertEqual(
            metadata,
            {
                "name": "Example achievement",
                "description": "Example description",
                "icon_url": "https://cdn.example/icon.png",
                "rarity": 12.5,
            },
        )
        self.assertEqual(missing["name"], "Fallback")
        self.assertIsNone(missing["rarity"])
        self.assertEqual(fetch.call_count, 1)
        self.assertEqual(
            fetch.call_args.args[0],
            "https://gameplay.gog.com/clients/456/users/123/achievements",
        )
        self.assertEqual(fetch.call_args.args[1], "token")

    def test_achievement_request_uses_selected_language(self) -> None:
        service = GOGAchievementService(logging.getLogger("test.gog"))
        response = MagicMock()
        response.__enter__.return_value = response
        response.read.return_value = b"{}"

        with patch(
            "plugin_backend.gog_api.urllib.request.urlopen", return_value=response
        ) as urlopen:
            with patch.object(service, "_get_ssl_context", return_value=None):
                service._fetch_json(
                    "https://gameplay.gog.com/clients/456/users/123/achievements",
                    "token",
                    "pl",
                )

        request = urlopen.call_args.args[0]
        headers = {header.lower(): value for header, value in request.headers.items()}
        self.assertEqual(headers["x-gog-lc"], "pl-PL")
        self.assertEqual(request.get_header("User-agent"), "GalaxyClient/2.0.45")
        self.assertEqual(request.get_header("Authorization"), "Bearer token")

    def test_ssl_context_is_reused_between_api_requests(self) -> None:
        service = GOGAchievementService(logging.getLogger("test.gog"))
        context = MagicMock()

        with patch("plugin_backend.gog_api.os.path.exists", return_value=True):
            with patch(
                "plugin_backend.gog_api.ssl.create_default_context",
                return_value=context,
            ) as create_context:
                first_context = service._get_ssl_context()
                second_context = service._get_ssl_context()

        self.assertIs(first_context, context)
        self.assertIs(second_context, context)
        create_context.assert_called_once()

    def test_achievement_cache_is_separate_for_each_language(self) -> None:
        service = GOGAchievementService(logging.getLogger("test.gog"))
        english_response = {
            "items": [
                {"achievement_key": "EXAMPLE_1", "name": "English name"},
            ]
        }
        polish_response = {
            "items": [
                {"achievement_key": "EXAMPLE_1", "name": "Polska nazwa"},
            ]
        }

        with patch.object(
            service, "_get_heroic_gog_auth", return_value=("token", "123")
        ):
            with patch.object(
                service,
                "_fetch_json",
                side_effect=[english_response, polish_response],
            ) as fetch:
                english = service.get_achievement_metadata(
                    "456", "EXAMPLE_1", "Fallback"
                )
                service.set_language("pl")
                polish = service.get_achievement_metadata(
                    "456", "EXAMPLE_1", "Fallback"
                )
                service.set_language("en")
                cached_english = service.get_achievement_metadata(
                    "456", "EXAMPLE_1", "Fallback"
                )

        self.assertEqual(english["name"], "English name")
        self.assertEqual(polish["name"], "Polska nazwa")
        self.assertEqual(cached_english["name"], "English name")
        self.assertEqual(fetch.call_count, 2)
        self.assertEqual(fetch.call_args_list[0].args[2], "en")
        self.assertEqual(fetch.call_args_list[1].args[2], "pl")

    def test_unsupported_language_is_rejected_without_changing_language(self) -> None:
        service = GOGAchievementService(logging.getLogger("test.gog"))

        with self.assertRaisesRegex(ValueError, "Unsupported achievement language"):
            service.set_language("de")

        self.assertEqual(service.language, "en")

    def test_invalid_api_metadata_fields_use_safe_string_fallbacks(self) -> None:
        service = GOGAchievementService(logging.getLogger("test.gog"))
        response = {
            "items": [
                {
                    "achievement_key": "EXAMPLE_2",
                    "name": 42,
                    "description": None,
                    "image_url_unlocked": ["invalid"],
                    "image_url_locked": "//cdn.example/locked.png",
                    "rarity": "not-a-number",
                }
            ]
        }
        with patch.object(
            service, "_get_heroic_gog_auth", return_value=("token", "123")
        ):
            with patch.object(service, "_fetch_json", return_value=response):
                metadata = service.get_achievement_metadata(
                    "456", "EXAMPLE_2", "Fallback"
                )

        self.assertEqual(
            metadata,
            {
                "name": "EXAMPLE_2",
                "description": "",
                "icon_url": "https://cdn.example/locked.png",
                "rarity": None,
            },
        )

    def test_api_failure_is_retried_after_cooldown(self) -> None:
        service = GOGAchievementService(logging.getLogger("test.gog"))
        current_time = [100.0]
        response = {
            "items": [
                {
                    "achievement_key": "EXAMPLE_3",
                    "name": "Recovered",
                }
            ]
        }
        with patch.object(
            service, "_get_heroic_gog_auth", return_value=("token", "123")
        ):
            with patch.object(
                service,
                "_fetch_json",
                side_effect=[TimeoutError("temporary failure"), response],
            ) as fetch:
                with patch(
                    "plugin_backend.gog_api.time.monotonic",
                    side_effect=lambda: current_time[0],
                ):
                    with self.assertLogs("test.gog", level="ERROR"):
                        fallback = service.get_achievement_metadata(
                            "456", "EXAMPLE_3", "Fallback"
                        )
                    cooldown_fallback = service.get_achievement_metadata(
                        "456", "EXAMPLE_3", "Fallback"
                    )
                    current_time[0] += GOG_API_RETRY_COOLDOWN_SECONDS
                    recovered = service.get_achievement_metadata(
                        "456", "EXAMPLE_3", "Fallback"
                    )

        self.assertEqual(fallback["name"], "Fallback")
        self.assertEqual(cooldown_fallback["name"], "Fallback")
        self.assertEqual(recovered["name"], "Recovered")
        self.assertEqual(fetch.call_count, 2)

    def test_unexpected_api_errors_are_not_silently_cached_as_fallbacks(self) -> None:
        service = GOGAchievementService(logging.getLogger("test.gog"))
        with patch.object(
            service, "_get_heroic_gog_auth", return_value=("token", "123")
        ):
            with patch.object(
                service, "_fetch_json", side_effect=RuntimeError("unexpected failure")
            ):
                with self.assertRaisesRegex(RuntimeError, "unexpected failure"):
                    service.get_achievement_metadata("456", "EXAMPLE_3", "Fallback")

    def test_game_achievements_include_unlocked_and_locked_entries(self) -> None:
        service = GOGAchievementService(logging.getLogger("test.gog"))
        response = {
            "items": [
                {
                    "achievement_key": "UNLOCKED",
                    "name": "Unlocked achievement",
                    "description": "Done",
                    "image_url_unlocked": "//cdn.example/unlocked.png",
                    "image_url_locked": "//cdn.example/locked.png",
                    "date_unlocked": "2026-12-01T12:00:00Z",
                    "visible": True,
                    "rarity": 4.2,
                },
                {
                    "achievement_key": "LOCKED",
                    "name": "Locked achievement",
                    "description": "Not done",
                    "image_url_unlocked": "//cdn.example/unlocked2.png",
                    "image_url_locked": "//cdn.example/locked2.png",
                    "date_unlocked": None,
                },
                {
                    "achievement_key": "HIDDEN",
                    "name": "Secret",
                    "visible": False,
                },
            ]
        }
        with patch.object(
            service, "_get_heroic_gog_auth", return_value=("token", "123")
        ):
            with patch.object(service, "_fetch_json", return_value=response):
                result = service.get_game_achievements("456")

        self.assertIsNone(result["error"])
        entries = {entry["key"]: entry for entry in result["achievements"]}
        self.assertEqual(
            entries["UNLOCKED"],
            {
                "key": "UNLOCKED",
                "name": "Unlocked achievement",
                "description": "Done",
                "icon_url": "https://cdn.example/unlocked.png",
                "unlocked": True,
                "unlock_time": "2026-12-01T12:00:00Z",
                "hidden": False,
                "rarity": 4.2,
            },
        )
        self.assertIsNone(entries["LOCKED"]["rarity"])
        self.assertEqual(entries["LOCKED"]["unlocked"], False)
        self.assertEqual(
            entries["LOCKED"]["icon_url"], "https://cdn.example/locked2.png"
        )
        self.assertTrue(entries["HIDDEN"]["hidden"])

    def test_game_achievements_force_refresh_updates_unlock_state(self) -> None:
        service = GOGAchievementService(logging.getLogger("test.gog"))
        locked_response = {
            "items": [
                {
                    "achievement_key": "EXAMPLE",
                    "name": "Example",
                    "date_unlocked": None,
                }
            ]
        }
        unlocked_response = {
            "items": [
                {
                    "achievement_key": "EXAMPLE",
                    "name": "Example",
                    "date_unlocked": "2026-12-01T12:00:00Z",
                }
            ]
        }
        with patch.object(
            service, "_get_heroic_gog_auth", return_value=("token", "123")
        ):
            with patch.object(
                service,
                "_fetch_json",
                side_effect=[locked_response, unlocked_response],
            ) as fetch:
                first = service.get_game_achievements("456")
                service.get_achievement_metadata("456", "EXAMPLE", "Fallback")
                second = service.get_game_achievements("456")

        self.assertFalse(first["achievements"][0]["unlocked"])
        self.assertTrue(second["achievements"][0]["unlocked"])
        self.assertEqual(fetch.call_count, 2)

    def test_game_achievements_report_fetch_failure_without_cache(self) -> None:
        service = GOGAchievementService(logging.getLogger("test.gog"))
        with patch.object(
            service, "_get_heroic_gog_auth", return_value=("token", "123")
        ):
            with patch.object(service, "_fetch_json", side_effect=TimeoutError("x")):
                with self.assertLogs("test.gog", level="ERROR"):
                    result = service.get_game_achievements("456")

        self.assertEqual(result, {"achievements": [], "error": "fetch_failed"})

    def test_log_unlock_marks_gog_achievement_unlocked_until_api_catches_up(
        self,
    ) -> None:
        service = GOGAchievementService(logging.getLogger("test.gog"))
        locked_response = {
            "items": [
                {
                    "achievement_key": "EXAMPLE",
                    "name": "Example",
                    "image_url_unlocked": "//cdn.example/unlocked.png",
                    "image_url_locked": "//cdn.example/locked.png",
                    "date_unlocked": None,
                }
            ]
        }
        unlocked_response = {
            "items": [
                {
                    "achievement_key": "EXAMPLE",
                    "name": "Example",
                    "image_url_unlocked": "//cdn.example/unlocked.png",
                    "image_url_locked": "//cdn.example/locked.png",
                    "date_unlocked": "2026-12-01T12:00:00Z",
                }
            ]
        }
        with patch.object(
            service, "_get_heroic_gog_auth", return_value=("token", "123")
        ):
            with patch.object(
                service,
                "_fetch_json",
                side_effect=[locked_response, locked_response, unlocked_response],
            ):
                initial = service.get_game_achievements("456")
                initial_unlocked = initial["achievements"][0]["unlocked"]
                unlock_time = service.mark_achievement_unlocked("456", "EXAMPLE")
                optimistic = service.get_game_achievements("456")
                synced = service.get_game_achievements("456")

        self.assertFalse(initial_unlocked)
        self.assertTrue(optimistic["achievements"][0]["unlocked"])
        self.assertEqual(optimistic["achievements"][0]["unlock_time"], unlock_time)
        self.assertEqual(
            optimistic["achievements"][0]["icon_url"],
            "https://cdn.example/unlocked.png",
        )
        self.assertEqual(
            synced["achievements"][0]["unlock_time"], "2026-12-01T12:00:00Z"
        )

    def test_progress_reflects_cached_catalog_and_optimistic_unlock(self) -> None:
        service = GOGAchievementService(logging.getLogger("test.gog"))
        response = {
            "items": [
                {"achievement_key": "ONE", "name": "One", "date_unlocked": "x"},
                {"achievement_key": "TWO", "name": "Two"},
            ]
        }
        with patch.object(
            service, "_get_heroic_gog_auth", return_value=("token", "123")
        ):
            with patch.object(service, "_fetch_json", return_value=response):
                service.get_game_achievements("456")
                before = service.get_achievement_progress("456")
                service.mark_achievement_unlocked("456", "TWO")
                after = service.get_achievement_progress("456")

        self.assertEqual(before, (1, 2))
        self.assertEqual(after, (2, 2))
        self.assertIsNone(service.get_achievement_progress(None))


if __name__ == "__main__":
    unittest.main()
