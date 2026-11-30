import logging
import os
import re
from typing import BinaryIO, Iterator, NamedTuple, Optional, Sequence

CLIENT_ID_SCAN_CHUNK_SIZE = 8192
COMET_LOG_PATHS = (
    os.path.expanduser(
        "~/.var/app/com.heroicgameslauncher.hgl/.local/state/Heroic/logs/runners/comet.log"
    ),
    os.path.expanduser("~/.local/state/Heroic/logs/runners/comet.log"),
)

CLIENT_ID_REGEX = re.compile(r"Client identified as\s+(\d+)")
UNLOCK_REGEX = re.compile(r"Unlocking achievement\s+([^,\r\n]+),\s*(.+)$")


class AchievementUnlock(NamedTuple):
    key: str
    fallback_name: str


def _iter_lines_from_end(log_file: BinaryIO) -> Iterator[str]:
    remaining = log_file.seek(0, os.SEEK_END)
    remainder = b""

    while remaining > 0:
        chunk_size = min(CLIENT_ID_SCAN_CHUNK_SIZE, remaining)
        remaining -= chunk_size
        log_file.seek(remaining)
        lines = (log_file.read(chunk_size) + remainder).splitlines()
        if not lines:
            continue

        remainder = lines[0]
        for line in reversed(lines[1:]):
            yield line.decode("utf-8", errors="ignore")

    if remainder:
        yield remainder.decode("utf-8", errors="ignore")


def find_latest_comet_log(
    paths: Optional[Sequence[str]] = None,
) -> Optional[str]:
    candidates = COMET_LOG_PATHS if paths is None else paths
    existing = [path for path in candidates if os.path.exists(path)]
    if not existing:
        return None

    readable = []
    for path in existing:
        try:
            os.stat(path)
            readable.append(path)
        except OSError:
            continue

    if not readable:
        return None
    try:
        return max(readable, key=os.path.getmtime)
    except OSError:
        return None


def extract_last_client_id(
    log_path: str,
    logger: Optional[logging.Logger] = None,
) -> Optional[str]:
    try:
        with open(log_path, "rb") as log_file:
            for line in _iter_lines_from_end(log_file):
                match = CLIENT_ID_REGEX.search(line)
                if match:
                    return match.group(1)
    except OSError as error:
        (logger or logging.getLogger(__name__)).error(
            "Failed to scan existing log for client_id: %s", error
        )
    return None


def parse_comet_line(line: str) -> tuple[Optional[str], Optional[AchievementUnlock]]:
    client_match = CLIENT_ID_REGEX.search(line)
    unlock_match = UNLOCK_REGEX.search(line)

    client_id = client_match.group(1) if client_match else None
    achievement = (
        AchievementUnlock(
            key=unlock_match.group(1).strip(),
            fallback_name=unlock_match.group(2).strip(),
        )
        if unlock_match
        else None
    )
    return client_id, achievement
