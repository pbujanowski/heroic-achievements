import { toaster } from "@decky/api";
import { FaTrophy } from "react-icons/fa";
import { formatRarityPercent, isRareAchievement } from "./achievements";
import type { AchievementEvent } from "./api";
import { DEFAULT_SETTINGS, type PluginSettings } from "./settings";
import { type Language, translations } from "./translations";

export const ACHIEVEMENT_TOAST_DURATION_MS = 6000;
export const ACHIEVEMENT_TOAST_SOUND = 6;

const RARE_GLOW =
  "rgba(255, 184, 78, 0.6) 0 0 2px 1px, rgba(255, 184, 78, 0.4) 0 0 16px 1px";

function fillTemplate(
  template: string,
  values: Record<string, string | number>,
): string {
  return template.replace(/\{(\w+)\}/g, (match, key) =>
    key in values ? String(values[key]) : match,
  );
}

export function showAchievementToast(
  achievement: AchievementEvent,
  lang: Language,
  settings: PluginSettings = DEFAULT_SETTINGS,
): void {
  if (!settings.notificationsEnabled) {
    return;
  }

  const t = translations[lang];
  const achievementTitle = achievement.title || t.toastTitle;
  const gameTitle = achievement.game_title?.trim() || null;
  const totalCount = achievement.total_count ?? 0;
  const completed = Boolean(achievement.completed && totalCount > 0);
  const rarityText = formatRarityPercent(achievement.rarity);
  const rare = isRareAchievement(achievement.rarity, true);

  const title = completed
    ? gameTitle
      ? fillTemplate(t.completionToastTitle, { game: gameTitle })
      : t.completionToastTitleFallback
    : achievementTitle;

  const metaParts = [
    completed ? null : gameTitle,
    !completed && totalCount > 0
      ? `${achievement.unlocked_count ?? 0}/${totalCount}`
      : null,
    rarityText ? `${rarityText}${rare ? ` ${t.achievementsRare}` : ""}` : null,
  ].filter((part): part is string => Boolean(part));

  const body = completed
    ? fillTemplate(t.completionToastBody, {
        count: totalCount,
        achievement: achievementTitle,
      })
    : [achievement.description?.trim() || t.toastTitle, metaParts.join(" • ")]
        .filter(Boolean)
        .join(" • ");

  const icon = achievement.icon_url ? (
    <img
      src={achievement.icon_url}
      alt="Trophy"
      style={{
        width: "100%",
        height: "100%",
        maxWidth: "32px",
        maxHeight: "32px",
        borderRadius: "4px",
        objectFit: "contain",
        display: "block",
        ...(rare || completed ? { boxShadow: RARE_GLOW } : {}),
      }}
    />
  ) : (
    <FaTrophy
      style={
        rare || completed
          ? {
              color: "#ffc83d",
              filter: "drop-shadow(0 0 6px rgba(255, 184, 78, 0.85))",
            }
          : undefined
      }
    />
  );

  toaster.toast({
    title,
    body,
    icon,
    duration: ACHIEVEMENT_TOAST_DURATION_MS,
    ...(settings.soundEnabled ? { sound: ACHIEVEMENT_TOAST_SOUND } : {}),
  });
}
