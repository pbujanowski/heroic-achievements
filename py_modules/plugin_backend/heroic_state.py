import os
from typing import Dict, Optional, Tuple

GOG_STORE = "gog"


def _parse_environ(data: bytes) -> Dict[str, str]:
    environment: Dict[str, str] = {}
    for entry in data.split(b"\0"):
        if b"=" not in entry:
            continue
        key, value = entry.split(b"=", 1)
        environment[key.decode("utf-8", errors="ignore")] = value.decode(
            "utf-8", errors="ignore"
        )
    return environment


def _gog_client_id_from_environ(environment: Dict[str, str]) -> Optional[str]:
    source = environment.get("HEROIC_APP_SOURCE")
    runner = environment.get("HEROIC_APP_RUNNER")
    if source != GOG_STORE and runner != GOG_STORE:
        return None

    app_name = environment.get("HEROIC_APP_NAME") or environment.get(
        "HEROIC_GAME_APP_NAME"
    )
    if not app_name or not app_name.isdigit():
        return None
    return app_name


def _process_cmdline(proc_root: str, pid: str) -> list[str]:
    try:
        with open(os.path.join(proc_root, pid, "cmdline"), "rb") as cmdline_file:
            raw = cmdline_file.read()
    except OSError:
        return []
    return [part.decode("utf-8", errors="ignore") for part in raw.split(b"\0") if part]


def _is_helper_process(cmdline: list[str]) -> bool:
    if not cmdline:
        return False
    executable = os.path.basename(cmdline[0]).lower()
    return executable in {"comet", "wineserver"}


def find_running_gog_client_id(proc_root: str = "/proc") -> Optional[str]:
    """Return the GOG client_id of a Heroic-launched game process, if running."""
    candidates: list[Tuple[int, str]] = []
    try:
        entries = os.listdir(proc_root)
    except OSError:
        return None

    for entry in entries:
        if not entry.isdigit():
            continue
        environ_path = os.path.join(proc_root, entry, "environ")
        try:
            with open(environ_path, "rb") as environ_file:
                environment = _parse_environ(environ_file.read())
        except OSError:
            continue

        client_id = _gog_client_id_from_environ(environment)
        if not client_id:
            continue
        if _is_helper_process(_process_cmdline(proc_root, entry)):
            continue
        candidates.append((int(entry), client_id))

    if not candidates:
        return None
    return max(candidates)[1]
