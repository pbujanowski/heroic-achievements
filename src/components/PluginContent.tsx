import { toaster } from "@decky/api";
import { ButtonItem, DropdownItem, PanelSection, PanelSectionRow } from "@decky/ui";
import { useCallback, useEffect, useRef, useState } from "react";
import { FaTrophy } from "react-icons/fa";
import { getPluginStatus, type PluginStatus } from "../api";
import { type Language, translations } from "../translations";

interface PluginContentProps {
  lang: Language;
  onLanguageChange: (language: Language) => void;
}

interface StatusState {
  status: PluginStatus | null;
  loading: boolean;
  error: boolean;
}

const languageOptions: Array<{ data: Language; label: string }> = [
  { data: "en", label: "English" },
  { data: "pl", label: "Polski" },
];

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
      duration: 6000,
      sound: 6,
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
                fontSize: "13px",
                color: !statusState.status.running
                  ? "#ff9800"
                  : statusState.status.active_log
                    ? "#4caf50"
                    : "#ff9800",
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
            <div style={{ fontSize: "12px", opacity: 0.85 }}>{t.statusLoading}</div>
          ) : null}
        </PanelSectionRow>
        <PanelSectionRow>
          {statusState.error && (
            <div style={{ fontSize: "12px", color: "#ff9800" }}>{t.statusError}</div>
          )}
          {statusState.status?.active_log ? (
            <div style={{ fontSize: "12px", opacity: 0.85, wordBreak: "break-all" }}>
              <div>{t.activeLog}</div>
              <div style={{ marginTop: "4px", color: "#4caf50" }}>
                {statusState.status.active_log}
              </div>
            </div>
          ) : statusState.status?.configured_files.length ? (
            <div style={{ fontSize: "12px", opacity: 0.85, wordBreak: "break-all" }}>
              <div>{t.detectedLogs}</div>
              {statusState.status.configured_files.map((file) => (
                <div key={file} style={{ marginTop: "4px", color: "#4caf50" }}>
                  • {file}
                </div>
              ))}
            </div>
          ) : statusState.status ? (
            <div style={{ fontSize: "12px", color: "#ff9800" }}>{t.configMissing}</div>
          ) : null}
          {statusState.loading && statusState.status && (
            <div style={{ fontSize: "12px", opacity: 0.7 }}>{t.refreshingStatus}</div>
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
