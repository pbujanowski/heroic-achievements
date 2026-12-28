import { call } from "@decky/api";
import type { Language } from "./translations";

export const ACHIEVEMENT_EVENT_NAME = "gog_achievement";
export type AchievementsError = "no_active_game" | "fetch_failed";

export interface PluginStatus {
  running: boolean;
  active_log: string | null;
  configured_files: string[];
}

export interface AchievementEvent {
  key?: string;
  title: string;
  description?: string;
  icon_url?: string;
  unlock_time?: string;
}

export interface Achievement {
  key: string;
  name: string;
  description: string;
  icon_url: string;
  unlocked: boolean;
  unlock_time: string | null;
  hidden: boolean;
}

export interface AchievementsResponse {
  client_id: string | null;
  achievements: Achievement[];
  error: AchievementsError | null;
}

export function getPluginStatus(): Promise<PluginStatus> {
  return call<[], PluginStatus>("get_status");
}

export function setPluginLanguage(language: Language): Promise<void> {
  return call<[language: Language], void>("set_language", language);
}

export function getAchievements(): Promise<AchievementsResponse> {
  return call<[], AchievementsResponse>("get_achievements");
}
