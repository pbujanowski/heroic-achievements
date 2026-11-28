import { call } from "@decky/api";

export interface PluginStatus {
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
