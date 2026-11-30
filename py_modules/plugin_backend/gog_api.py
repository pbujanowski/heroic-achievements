import json
import logging
import os
import ssl
import time
import urllib.error
import urllib.request
from typing import Any, Dict, Iterator, Optional, Sequence, Tuple

from plugin_backend.models import AchievementCache, AchievementMetadata, Language

HEROIC_GOG_AUTH_PATHS = (
    os.path.expanduser(
        "~/.var/app/com.heroicgameslauncher.hgl/config/heroic/gog_store/auth.json"
    ),
    os.path.expanduser("~/.config/heroic/gog_store/auth.json"),
)
LANGUAGE_LOCALES: Dict[str, Tuple[Language, str]] = {
    "en": ("en", "en-US"),
    "pl": ("pl", "pl-PL"),
}
GOG_API_BASE_URL = "https://gameplay.gog.com"
GOG_API_TIMEOUT_SECONDS = 8
GOG_API_USER_AGENT = "GalaxyClient/2.0.45"
DEFAULT_GOG_USER_ID = "0"
GOG_API_RETRY_COOLDOWN_SECONDS = 30
CA_BUNDLE_PATHS = (
    "/etc/ssl/certs/ca-certificates.crt",
    "/etc/pki/tls/certs/ca-bundle.crt",
)


def iter_auth_entries(value: Any) -> Iterator[Dict[str, Any]]:
    """Yield dictionaries recursively to support nested Heroic auth layouts."""
    if not isinstance(value, dict):
        return

    yield value
    for nested in value.values():
        if isinstance(nested, dict):
            yield from iter_auth_entries(nested)
        elif isinstance(nested, list):
            for item in nested:
                if isinstance(item, dict):
                    yield from iter_auth_entries(item)


def read_heroic_gog_auth(
    paths: Optional[Sequence[str]] = None,
    logger: Optional[logging.Logger] = None,
) -> Tuple[Optional[str], Optional[str]]:
    auth_paths = HEROIC_GOG_AUTH_PATHS if paths is None else paths
    log = logger or logging.getLogger(__name__)

    for path in auth_paths:
        if not os.path.exists(path):
            continue
        try:
            with open(path, "r", encoding="utf-8") as auth_file:
                data = json.load(auth_file)

            if not isinstance(data, dict):
                log.warning("Unexpected GOG auth data in %s.", path)
                continue

            for entry in iter_auth_entries(data):
                token = entry.get("access_token") or entry.get("accessToken")
                user_id = (
                    entry.get("userId") or entry.get("user_id") or entry.get("userID")
                )
                if token and user_id:
                    return str(token), str(user_id)
        except (OSError, UnicodeError, json.JSONDecodeError) as error:
            log.error("Failed to read Heroic GOG auth from %s: %s", path, error)
    return None, None


class GOGAchievementService:
    def __init__(
        self,
        logger: logging.Logger,
        auth_paths: Optional[Sequence[str]] = None,
    ) -> None:
        self.logger = logger
        self.auth_paths = auth_paths
        self.achievements_cache: AchievementCache = {}
        self.language: Language = "en"
        self._retry_after: Dict[Tuple[str, Language], float] = {}
        self._ssl_context: Optional[ssl.SSLContext] = None

    def set_language(self, language: str) -> None:
        preference = LANGUAGE_LOCALES.get(language)
        if preference is None:
            raise ValueError(f"Unsupported achievement language: {language}")
        self.language = preference[0]

    def _get_heroic_gog_auth(self) -> Tuple[Optional[str], Optional[str]]:
        return read_heroic_gog_auth(self.auth_paths, self.logger)

    def _get_ssl_context(self) -> ssl.SSLContext:
        if self._ssl_context is not None:
            return self._ssl_context

        for ca_path in CA_BUNDLE_PATHS:
            if os.path.exists(ca_path):
                try:
                    self._ssl_context = ssl.create_default_context(cafile=ca_path)
                    return self._ssl_context
                except (OSError, ssl.SSLError) as error:
                    self.logger.warning(
                        "Failed to load CA bundle %s: %s", ca_path, error
                    )
        self._ssl_context = ssl.create_default_context()
        return self._ssl_context

    def _fetch_json(
        self,
        url: str,
        token: Optional[str] = None,
        language: Language = "en",
    ) -> Any:
        headers = {
            "User-Agent": GOG_API_USER_AGENT,
            "Accept": "application/json",
            "X-Gog-Lc": LANGUAGE_LOCALES[language][1],
        }
        if token:
            headers["Authorization"] = f"Bearer {token}"

        request = urllib.request.Request(url, headers=headers)
        context = self._get_ssl_context()
        with urllib.request.urlopen(
            request, timeout=GOG_API_TIMEOUT_SECONDS, context=context
        ) as response:
            return json.loads(response.read().decode("utf-8"))

    def _fetch_achievement_catalog(
        self, client_id: str, language: Language
    ) -> Dict[str, AchievementMetadata]:
        token, user_id = self._get_heroic_gog_auth()
        if not token or not user_id:
            self.logger.warning(
                "Heroic GOG auth token or userId not found in auth.json."
            )
            user_id = DEFAULT_GOG_USER_ID

        achievements_url = (
            f"{GOG_API_BASE_URL}/clients/{client_id}/users/{user_id}/achievements"
        )
        self.logger.info(
            "Fetching GOG achievements from: %s (token_present=%s)",
            achievements_url,
            bool(token),
        )
        achievement_data = self._fetch_json(achievements_url, token, language)
        if not isinstance(achievement_data, dict):
            raise ValueError("GOG achievements API returned a non-object response")
        items = achievement_data.get("items", [])
        if not isinstance(items, list):
            raise ValueError("GOG achievements API returned an invalid items value")

        mapped: Dict[str, AchievementMetadata] = {}
        for item in items:
            if not isinstance(item, dict):
                continue
            key = str(item.get("achievement_key") or item.get("id") or "")
            if not key:
                continue

            name = item.get("name")
            if not isinstance(name, str):
                name = key
            description = item.get("description")
            if not isinstance(description, str):
                description = ""

            icon = item.get("image_url_unlocked")
            if not isinstance(icon, str) or not icon:
                icon = item.get("image_url_locked")
            if not isinstance(icon, str):
                icon = ""
            if icon.startswith("//"):
                icon = "https:" + icon
            mapped[key] = {
                "name": name,
                "description": description,
                "icon_url": icon,
            }

        return mapped

    def get_achievement_metadata(
        self,
        client_id: Optional[str],
        ach_key: str,
        fallback_name: str,
    ) -> AchievementMetadata:
        language = self.language
        cache_key = (client_id, language) if client_id else None
        retry_in_cooldown = False
        if cache_key is not None and cache_key not in self.achievements_cache:
            now = time.monotonic()
            for failed_key, retry_after in tuple(self._retry_after.items()):
                if retry_after <= now:
                    del self._retry_after[failed_key]

            retry_after = self._retry_after.get(cache_key)
            if retry_after is not None and now < retry_after:
                retry_in_cooldown = True
            else:
                self._retry_after.pop(cache_key, None)
                try:
                    mapped = self._fetch_achievement_catalog(cache_key[0], language)
                except (
                    urllib.error.URLError,
                    TimeoutError,
                    OSError,
                    ValueError,
                ) as error:
                    self.logger.error(
                        "Failed to fetch achievements from GOG API: %s", error
                    )
                    self._retry_after[cache_key] = (
                        time.monotonic() + GOG_API_RETRY_COOLDOWN_SECONDS
                    )
                    retry_in_cooldown = True
                else:
                    self.achievements_cache[cache_key] = mapped
                    self.logger.info(
                        "Cached %s achievements for client_id=%s, language=%s.",
                        len(mapped),
                        client_id,
                        language,
                    )

        cached_game = (
            self.achievements_cache.get(cache_key, {}) if cache_key is not None else {}
        )
        if ach_key in cached_game:
            return cached_game[ach_key]

        if retry_in_cooldown:
            self.logger.debug(
                "Using fallback metadata during GOG API retry cooldown for "
                "client_id=%s, achievement_key=%s.",
                client_id,
                ach_key,
            )
        else:
            self.logger.warning(
                "Achievement key '%s' not found in API response, using fallback.",
                ach_key,
            )
        return {
            "name": fallback_name or ach_key,
            "description": "",
            "icon_url": "",
        }
