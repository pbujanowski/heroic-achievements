import { toaster } from "@decky/api";
import { ButtonItem, DropdownItem, PanelSection, PanelSectionRow } from "@decky/ui";
import { type CSSProperties, useCallback, useEffect, useRef, useState } from "react";
import { FaTrophy } from "react-icons/fa";
import { getPluginStatus, type PluginStatus } from "../api";
import {
  ACHIEVEMENT_TOAST_DURATION_MS,
  ACHIEVEMENT_TOAST_SOUND,
} from "../notifications";
import { type Language, SUPPORTED_LANGUAGES, translations } from "../translations";

interface PluginContentProps {
  lang: Language;
  onLanguageChange: (language: Language) => void;
}

interface StatusState {
  status: PluginStatus | null;
  loading: boolean;
  error: boolean;
}

const LANGUAGE_LABELS: Record<Language, string> = {
  en: "English",
  pl: "Polski",
};
const languageOptions = SUPPORTED_LANGUAGES.map((language) => ({
  data: language,
  label: LANGUAGE_LABELS[language],
}));
const STATUS_COLORS = {
  active: "#4caf50",
  warning: "#ff9800",
};
const STATUS_STYLES = {
  status: { fontSize: 13 },
  warning: { fontSize: 12, color: STATUS_COLORS.warning },
  detail: {
    fontSize: 12,
    opacity: 0.85,
    wordBreak: "break-all",
  },
  activePath: { marginTop: 4, color: STATUS_COLORS.active },
  refreshing: { fontSize: 12, opacity: 0.7 },
} satisfies Record<string, CSSProperties>;

export function PluginContent({ lang, onLanguageChange }: PluginContentProps) {
  const t = translations[lang];
  const [statusState, setStatusState] = useState<StatusState>({
    status: null,
    loading: true,
    error: false,
  });
  const mounted = useRef(false);

  const refreshStatus = useCallback(async () => {
    setStatusState((current) => ({ ...current, loading: true, error: false }));

    try {
      const status = await getPluginStatus();
      if (mounted.current) {
        setStatusState({ status, loading: false, error: false });
      }
    } catch (error: unknown) {
      console.error("Failed to load plugin status:", error);
      if (mounted.current) {
        setStatusState((current) => ({ ...current, loading: false, error: true }));
      }
    }
  }, []);

  useEffect(() => {
    mounted.current = true;
    void refreshStatus();
    return () => {
      mounted.current = false;
    };
  }, [refreshStatus]);

  const triggerTestToast = () => {
    toaster.toast({
      title: t.testAchievementName,
      body: t.testAchievementDesc,
      icon: <FaTrophy />,
      duration: ACHIEVEMENT_TOAST_DURATION_MS,
      sound: ACHIEVEMENT_TOAST_SOUND,
    });
  };

  return (
    <>
      <PanelSection title={t.settingsTitle}>
        <PanelSectionRow>
          <DropdownItem
            label={t.languageLabel}
            rgOptions={languageOptions}
            selectedOption={lang}
            onChange={(option) => onLanguageChange(option.data)}
          />
        </PanelSectionRow>
      </PanelSection>

      <PanelSection title={t.statusTitle}>
        <PanelSectionRow>
          {statusState.status ? (
            <div
              style={{
                ...STATUS_STYLES.status,
                color: !statusState.status.running
                  ? STATUS_COLORS.warning
                  : statusState.status.active_log
                    ? STATUS_COLORS.active
                    : STATUS_COLORS.warning,
              }}
            >
              {!statusState.status.running
                ? t.watcherStopped
                : statusState.status.active_log
                  ? t.monitoringActive
                  : statusState.status.configured_files.length > 0
                    ? t.watcherConnecting
                    : t.watcherWaiting}
            </div>
          ) : statusState.loading ? (
            <div style={STATUS_STYLES.detail}>{t.statusLoading}</div>
          ) : null}
        </PanelSectionRow>
        <PanelSectionRow>
          {statusState.error && (
            <div style={STATUS_STYLES.warning}>{t.statusError}</div>
          )}
          {statusState.status?.active_log ? (
            <div style={STATUS_STYLES.detail}>
              <div>{t.activeLog}</div>
              <div style={STATUS_STYLES.activePath}>
                {statusState.status.active_log}
              </div>
            </div>
          ) : statusState.status?.configured_files.length ? (
            <div style={STATUS_STYLES.detail}>
              <div>{t.detectedLogs}</div>
              {statusState.status.configured_files.map((file) => (
                <div key={file} style={STATUS_STYLES.activePath}>
                  • {file}
                </div>
              ))}
            </div>
          ) : statusState.status ? (
            <div style={STATUS_STYLES.warning}>{t.configMissing}</div>
          ) : null}
          {statusState.loading && statusState.status && (
            <div style={STATUS_STYLES.refreshing}>{t.refreshingStatus}</div>
          )}
        </PanelSectionRow>
        <PanelSectionRow>
          <ButtonItem
            layout="below"
            disabled={statusState.loading}
            onClick={() => void refreshStatus()}
          >
            {statusState.loading ? t.refreshingStatus : t.refreshStatus}
          </ButtonItem>
        </PanelSectionRow>
      </PanelSection>

      <PanelSection title={t.testTitle}>
        <PanelSectionRow>
          <ButtonItem layout="below" onClick={triggerTestToast}>
            {t.testButton}
          </ButtonItem>
        </PanelSectionRow>
      </PanelSection>
    </>
  );
}
