export type Language = "en" | "pl";

export const isLanguage = (value: string | null): value is Language =>
  value === "en" || value === "pl";

export const translations = {
  en: {
    pluginName: "Heroic GOG Achievements",
    settingsTitle: "Settings",
    languageLabel: "Language",
    statusTitle: "Comet Log Watcher Status",
    monitoringActive: "Real-time log monitoring active",
    statusLoading: "Loading plugin status...",
    statusError: "Unable to load plugin status.",
    configFound: "Detected Comet log file:",
    configMissing: "Comet log not found yet (launch a GOG game once in Heroic).",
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
    monitoringActive: "Nasłuchiwanie logów w czasie rzeczywistym aktywne",
    statusLoading: "Ładowanie statusu wtyczki...",
    statusError: "Nie można załadować statusu wtyczki.",
    configFound: "Wykryty plik logu Comet:",
    configMissing: "Nie znaleziono logu Comet (uruchom raz grę GOG w Heroic).",
    testTitle: "Testowanie",
    testButton: "Przetestuj powiadomienie",
    toastTitle: "Osiągnięcie GOG odblokowane!",
    testAchievementName: "Przykładowe osiągnięcie",
    testAchievementDesc: "To jest przykładowe powiadomienie.",
  },
};
