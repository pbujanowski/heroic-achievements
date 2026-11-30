export const SUPPORTED_LANGUAGES = ["en", "pl"] as const;

export type Language = (typeof SUPPORTED_LANGUAGES)[number];

export const isLanguage = (value: string | null): value is Language =>
  SUPPORTED_LANGUAGES.some((language) => language === value);

export const translations = {
  en: {
    pluginName: "Heroic GOG Achievements",
    settingsTitle: "Settings",
    languageLabel: "Language",
    statusTitle: "Comet Log Watcher Status",
    monitoringActive: "Monitoring Comet log",
    watcherConnecting: "Comet log found. Connecting...",
    watcherWaiting: "Waiting for a Comet log. Launch a GOG game in Heroic.",
    watcherStopped: "Log watcher is not running.",
    statusLoading: "Loading plugin status...",
    statusError: "Unable to load plugin status.",
    activeLog: "Active Comet log:",
    detectedLogs: "Detected Comet log files:",
    configMissing: "Comet log not found yet (launch a GOG game once in Heroic).",
    refreshStatus: "Refresh status",
    refreshingStatus: "Refreshing status...",
    testTitle: "Test",
    testButton: "Test Achievement Notification",
    toastTitle: "GOG Achievement Unlocked!",
    testAchievementName: "Example Achievement",
    testAchievementDesc: "This is a test notification.",
  },
  pl: {
    pluginName: "Osiągnięcia GOG (Heroic)",
    settingsTitle: "Ustawienia",
    languageLabel: "Język",
    statusTitle: "Status monitorowania Comet",
    monitoringActive: "Monitorowanie logu Comet",
    watcherConnecting: "Znaleziono log Comet. Łączenie...",
    watcherWaiting: "Oczekiwanie na log Comet. Uruchom grę GOG w Heroic.",
    watcherStopped: "Monitor logu nie jest uruchomiony.",
    statusLoading: "Ładowanie statusu wtyczki...",
    statusError: "Nie można załadować statusu wtyczki.",
    activeLog: "Aktywny log Comet:",
    detectedLogs: "Wykryte pliki logu Comet:",
    configMissing: "Nie znaleziono logu Comet (uruchom raz grę GOG w Heroic).",
    refreshStatus: "Odśwież status",
    refreshingStatus: "Odświeżanie statusu...",
    testTitle: "Testowanie",
    testButton: "Przetestuj powiadomienie",
    toastTitle: "Osiągnięcie GOG odblokowane!",
    testAchievementName: "Przykładowe osiągnięcie",
    testAchievementDesc: "To jest przykładowe powiadomienie.",
  },
};
