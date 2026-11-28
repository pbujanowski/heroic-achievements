from typing import Dict, TypedDict


class AchievementMetadata(TypedDict):
    name: str
    description: str
    icon_url: str


class AchievementEventPayload(TypedDict):
    title: str
    description: str
    icon_url: str


AchievementCache = Dict[str, Dict[str, AchievementMetadata]]
