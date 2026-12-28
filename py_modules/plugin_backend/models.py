from typing import Dict, List, Literal, Optional, Tuple, TypedDict

Language = Literal["en", "pl"]


class AchievementMetadata(TypedDict):
    name: str
    description: str
    icon_url: str


class AchievementItem(TypedDict):
    key: str
    name: str
    description: str
    icon_url: str
    unlocked: bool
    unlock_time: Optional[str]
    hidden: bool


class AchievementEventPayload(TypedDict):
    key: str
    title: str
    description: str
    icon_url: str
    unlock_time: str


class AchievementsResult(TypedDict):
    achievements: List[AchievementItem]
    error: Optional[str]


AchievementCache = Dict[Tuple[str, Language], Dict[str, AchievementMetadata]]
AchievementCatalogCache = Dict[Tuple[str, Language], List[AchievementItem]]
