import { toaster } from "@decky/api";
import { FaTrophy } from "react-icons/fa";
import type { AchievementEvent } from "./api";
import { type Language, translations } from "./translations";

export const ACHIEVEMENT_TOAST_DURATION_MS = 6000;
export const ACHIEVEMENT_TOAST_SOUND = 6;

export function showAchievementToast(
  achievement: AchievementEvent,
  lang: Language,
): void {
  const t = translations[lang];
  const title = achievement.title || t.toastTitle;
  const body = achievement.description?.trim() || t.toastTitle;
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
      }}
    />
  ) : (
    <FaTrophy />
  );

  toaster.toast({
    title,
    body,
    icon,
    duration: ACHIEVEMENT_TOAST_DURATION_MS,
    sound: ACHIEVEMENT_TOAST_SOUND,
  });
}
