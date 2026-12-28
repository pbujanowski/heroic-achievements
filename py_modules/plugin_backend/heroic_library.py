import json
import logging
import os
from typing import Any, Dict, Iterator, Optional, Sequence

HEROIC_GOG_LIBRARY_PATHS = (
    os.path.expanduser(
        "~/.var/app/com.heroicgameslauncher.hgl/config/heroic/store_cache/gog_library.json"
    ),
    os.path.expanduser(
        "~/.var/app/com.heroicgameslauncher.hgl/config/heroic/gog_store/library.json"
    ),
    os.path.expanduser("~/.config/heroic/store_cache/gog_library.json"),
    os.path.expanduser("~/.config/heroic/gog_store/library.json"),
)


def _iter_library_games(data: Any) -> Iterator[Dict[str, Any]]:
    games = data.get("games") if isinstance(data, dict) else data
    if not isinstance(games, list):
        return
    for game in games:
        if isinstance(game, dict):
            yield game


def read_gog_library_titles(
    paths: Optional[Sequence[str]] = None,
    logger: Optional[logging.Logger] = None,
) -> Dict[str, str]:
    """Return a mapping of GOG app_name/client_id to Heroic library titles."""
    library_paths = HEROIC_GOG_LIBRARY_PATHS if paths is None else paths
    log = logger or logging.getLogger(__name__)
    titles: Dict[str, str] = {}

    for path in library_paths:
        if not os.path.exists(path):
            continue
        try:
            with open(path, "r", encoding="utf-8") as library_file:
                data = json.load(library_file)
        except (OSError, UnicodeError, json.JSONDecodeError) as error:
            log.warning("Failed to read Heroic GOG library from %s: %s", path, error)
            continue

        for game in _iter_library_games(data):
            app_name = game.get("app_name") or game.get("appName")
            title = game.get("title")
            if not isinstance(app_name, (str, int)) or isinstance(app_name, bool):
                continue
            if not isinstance(title, str) or not title.strip():
                continue
            titles.setdefault(str(app_name).strip(), title.strip())

    return titles


def find_game_title(
    client_id: Optional[str],
    paths: Optional[Sequence[str]] = None,
    logger: Optional[logging.Logger] = None,
) -> Optional[str]:
    if not client_id:
        return None
    return read_gog_library_titles(paths, logger).get(str(client_id))
