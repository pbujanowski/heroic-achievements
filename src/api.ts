import { call } from "@decky/api";
import type { Language } from "./translations";

export const ACHIEVEMENT_EVENT_NAME = "gog_achievement";

export interface PluginStatus {
  running: boolean;
  active_log: string | null;
  configured_files: string[];
}

export interface AchievementEvent {
  title: string;
  description?: string;
  icon_url?: string;
}

export function getPluginStatus(): Promise<PluginStatus> {
  return call<[], PluginStatus>("get_status");
}

export function setPluginLanguage(language: Language): Promise<void> {
  return call<[language: Language], void>("set_language", language);
}
