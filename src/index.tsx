import { addEventListener, definePlugin, removeEventListener } from "@decky/api";
import { useState } from "react";
import { FaTrophy } from "react-icons/fa";
import {
  ACHIEVEMENT_EVENT_NAME,
  type AchievementEvent,
  setPluginLanguage,
} from "./api";
import { PluginContent } from "./components/PluginContent";
import { showAchievementToast } from "./notifications";
import { isLanguage, type Language, translations } from "./translations";

const STORAGE_KEY = "heroic_achievements_lang";
const LEGACY_STORAGE_KEY = "heroic_gog_ach_lang";

export default definePlugin(() => {
  const savedLang = localStorage.getItem(STORAGE_KEY);
  const legacyLang = localStorage.getItem(LEGACY_STORAGE_KEY);
  let currentLang: Language;

  if (isLanguage(savedLang)) {
    currentLang = savedLang;
    localStorage.removeItem(LEGACY_STORAGE_KEY);
  } else if (isLanguage(legacyLang)) {
    currentLang = legacyLang;
    localStorage.setItem(STORAGE_KEY, currentLang);
    localStorage.removeItem(LEGACY_STORAGE_KEY);
  } else {
    currentLang = "en";
  }

  const syncLanguage = async (language: Language) => {
    try {
      await setPluginLanguage(language);
    } catch (error: unknown) {
      console.error("Failed to set achievement language:", error);
    }
  };

  const handleLanguageChange = async (newLang: Language) => {
    currentLang = newLang;
    localStorage.setItem(STORAGE_KEY, newLang);
    await syncLanguage(newLang);
  };

  void syncLanguage(currentLang);

  const listener = addEventListener<[data: AchievementEvent]>(
    ACHIEVEMENT_EVENT_NAME,
    (data) => {
      showAchievementToast(data, currentLang);
    },
  );

  const PluginPanel = () => {
    const [lang, setLangState] = useState<Language>(currentLang);

    const updateLang = async (newLang: Language) => {
      await handleLanguageChange(newLang);
      setLangState(newLang);
    };

    return <PluginContent lang={lang} onLanguageChange={updateLang} />;
  };

  return {
    name: translations[currentLang].pluginName,
    content: <PluginPanel />,
    icon: <FaTrophy />,
    onDismount() {
      removeEventListener(ACHIEVEMENT_EVENT_NAME, listener);
    },
  };
});
