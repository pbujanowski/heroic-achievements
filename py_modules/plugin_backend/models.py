from typing import Dict, Literal, Tuple, TypedDict

Language = Literal["en", "pl"]


class AchievementMetadata(TypedDict):
    name: str
    description: str
    icon_url: str


class AchievementEventPayload(TypedDict):
    title: str
    description: str
    icon_url: str


AchievementCache = Dict[Tuple[str, Language], Dict[str, AchievementMetadata]]
