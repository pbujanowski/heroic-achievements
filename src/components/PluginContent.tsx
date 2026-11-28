import { toaster } from "@decky/api";
import { ButtonItem, DropdownItem, PanelSection, PanelSectionRow } from "@decky/ui";
import { useEffect, useState } from "react";
import { FaTrophy } from "react-icons/fa";
import { getPluginStatus, type PluginStatus } from "../api";
import { type Language, translations } from "../translations";

interface PluginContentProps {
  lang: Language;
  onLanguageChange: (language: Language) => void;
}

type StatusState =
  | { kind: "loading" }
  | { kind: "loaded"; status: PluginStatus }
  | { kind: "error" };

const languageOptions: Array<{ data: Language; label: string }> = [
  { data: "en", label: "English" },
  { data: "pl", label: "Polski" },
];

export function PluginContent({ lang, onLanguageChange }: PluginContentProps) {
  const t = translations[lang];
  const [statusState, setStatusState] = useState<StatusState>({
    kind: "loading",
  });

  useEffect(() => {
    let active = true;

    void getPluginStatus()
      .then((status) => {
        if (active) {
          setStatusState({ kind: "loaded", status });
        }
      })
      .catch((error: unknown) => {
        console.error("Failed to load plugin status:", error);
        if (active) {
          setStatusState({ kind: "error" });
        }
      });

    return () => {
      active = false;
    };
  }, []);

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
          <div style={{ fontSize: "13px" }}>{t.monitoringActive}</div>
        </PanelSectionRow>
        <PanelSectionRow>
          {statusState.kind === "loading" ? (
            <div style={{ fontSize: "12px", opacity: 0.85 }}>{t.statusLoading}</div>
          ) : statusState.kind === "error" ? (
            <div style={{ fontSize: "12px", color: "#ff9800" }}>{t.statusError}</div>
          ) : statusState.status.configured_files.length > 0 ? (
            <div
              style={{
                fontSize: "12px",
                opacity: 0.85,
                wordBreak: "break-all",
              }}
            >
              <div>{t.configFound}</div>
              {statusState.status.configured_files.map((file) => (
                <div key={file} style={{ marginTop: "4px", color: "#4caf50" }}>
                  • {file}
                </div>
              ))}
            </div>
          ) : (
            <div style={{ fontSize: "12px", color: "#ff9800" }}>{t.configMissing}</div>
          )}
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
