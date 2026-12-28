import { addEventListener, removeEventListener } from "@decky/api";
import {
  ButtonItem,
  DropdownItem,
  Field,
  PanelSection,
  PanelSectionRow,
  ToggleField,
} from "@decky/ui";
import { type CSSProperties, useCallback, useEffect, useRef, useState } from "react";
import { FaCheckCircle, FaLock, FaTrophy } from "react-icons/fa";
import { formatRarityPercent, isRareAchievement } from "../achievements";
import {
  ACHIEVEMENT_EVENT_NAME,
  type Achievement,
  type AchievementEvent,
  type AchievementsResponse,
  getAchievements,
  getPluginStatus,
  type PluginStatus,
} from "../api";
import { showAchievementToast } from "../notifications";
import type { PluginSettings } from "../settings";
import { type Language, SUPPORTED_LANGUAGES, translations } from "../translations";

interface PluginContentProps {
  lang: Language;
  onLanguageChange: (language: Language) => void | Promise<void>;
  settings: PluginSettings;
  onSettingsChange: (settings: PluginSettings) => void;
}

interface StatusState {
  status: PluginStatus | null;
  loading: boolean;
  error: boolean;
}

type AchievementFilter = "all" | "unlocked" | "locked" | "rare";

const ACHIEVEMENT_PAGE_SIZE = 10;
const ACHIEVEMENT_FILTERS: AchievementFilter[] = ["all", "unlocked", "locked", "rare"];
const STATUS_POLL_INTERVAL_MS = 4000;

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
  gold: "#ffc83d",
};
const RARE_GLOW =
  "rgba(255, 184, 78, 0.6) 0 0 2px 1px, rgba(255, 184, 78, 0.4) 0 0 16px 1px";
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
const ACHIEVEMENT_STYLES = {
  progressHeader: {
    display: "flex",
    alignItems: "center",
    gap: 12,
  },
  progressDetails: {
    minWidth: 0,
    flex: 1,
  },
  progressRing: {
    width: 58,
    height: 58,
    borderRadius: "50%",
    display: "flex",
    alignItems: "center",
    justifyContent: "center",
    flexShrink: 0,
  },
  progressRingInner: {
    width: 46,
    height: 46,
    borderRadius: "50%",
    backgroundColor: "rgba(15, 25, 35, 0.85)",
    display: "flex",
    alignItems: "center",
    justifyContent: "center",
    fontSize: 12,
    fontWeight: 600,
  },
  gameTitle: {
    fontSize: 14,
    fontWeight: 600,
    marginBottom: 4,
  },
  summaryRow: {
    display: "flex",
    justifyContent: "space-between",
    alignItems: "center",
    gap: 8,
    fontSize: 13,
    marginBottom: 2,
  },
  completedBadge: {
    marginLeft: 6,
    padding: "1px 6px",
    borderRadius: 4,
    backgroundColor: "rgba(255, 200, 61, 0.16)",
    color: STATUS_COLORS.gold,
    fontSize: 11,
    fontWeight: 600,
  },
  rareSummary: {
    fontSize: 11,
    color: STATUS_COLORS.gold,
    marginTop: 2,
  },
  message: { fontSize: 12, opacity: 0.85 },
  achievementRow: { width: "100%", paddingTop: 4, paddingBottom: 4 },
  item: {
    display: "flex",
    alignItems: "flex-start",
    gap: 10,
    width: "100%",
  },
  icon: {
    width: 40,
    height: 40,
    borderRadius: 6,
    objectFit: "cover",
    flexShrink: 0,
    display: "flex",
    alignItems: "center",
    justifyContent: "center",
    backgroundColor: "rgba(255, 255, 255, 0.08)",
    color: "#ffc83d",
    fontSize: 20,
  },
  lockedIcon: { filter: "grayscale(1)", opacity: 0.5 },
  rareIcon: { boxShadow: RARE_GLOW },
  content: { minWidth: 0, flex: 1 },
  titleRow: {
    display: "flex",
    alignItems: "center",
    gap: 6,
    fontSize: 13,
    fontWeight: 600,
  },
  lockedTitle: { opacity: 0.6 },
  description: {
    fontSize: 12,
    opacity: 0.8,
    marginTop: 2,
    lineHeight: 1.3,
  },
  lockedDescription: { opacity: 0.5 },
  meta: {
    display: "flex",
    alignItems: "center",
    gap: 5,
    fontSize: 11,
    marginTop: 3,
    opacity: 0.7,
  },
  unlockedMeta: { color: STATUS_COLORS.active, opacity: 1 },
  rareMeta: { color: STATUS_COLORS.gold, opacity: 1 },
} satisfies Record<string, CSSProperties>;

function formatUnlockTime(value: string, lang: Language): string {
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) {
    return value;
  }
  return date.toLocaleDateString(lang === "pl" ? "pl-PL" : "en-US", {
    year: "numeric",
    month: "short",
    day: "numeric",
  });
}

function AchievementRow({
  achievement,
  lang,
}: {
  achievement: Achievement;
  lang: Language;
}) {
  const t = translations[lang];
  const hiddenLocked = achievement.hidden && !achievement.unlocked;
  const name = hiddenLocked ? t.achievementsHidden : achievement.name;
  const description = hiddenLocked ? t.achievementsHiddenDesc : achievement.description;
  const rarityText = formatRarityPercent(achievement.rarity);
  const rareUnlocked = isRareAchievement(achievement.rarity, achievement.unlocked);
  const rareLabel =
    rarityText && isRareAchievement(achievement.rarity, true)
      ? ` ${t.achievementsRare}`
      : "";
  const iconStyle = {
    ...ACHIEVEMENT_STYLES.icon,
    ...(achievement.unlocked ? {} : ACHIEVEMENT_STYLES.lockedIcon),
    ...(rareUnlocked ? ACHIEVEMENT_STYLES.rareIcon : {}),
  };

  return (
    <div style={ACHIEVEMENT_STYLES.item}>
      {achievement.icon_url ? (
        <img src={achievement.icon_url} alt="" style={iconStyle} />
      ) : (
        <div style={iconStyle}>
          <FaTrophy />
        </div>
      )}
      <div style={ACHIEVEMENT_STYLES.content}>
        <div
          style={{
            ...ACHIEVEMENT_STYLES.titleRow,
            ...(achievement.unlocked ? {} : ACHIEVEMENT_STYLES.lockedTitle),
          }}
        >
          {achievement.unlocked ? (
            <FaCheckCircle color={STATUS_COLORS.active} />
          ) : (
            <FaLock />
          )}
          <span>{name}</span>
        </div>
        {description && (
          <div
            style={{
              ...ACHIEVEMENT_STYLES.description,
              ...(achievement.unlocked ? {} : ACHIEVEMENT_STYLES.lockedDescription),
            }}
          >
            {description}
          </div>
        )}
        <div
          style={{
            ...ACHIEVEMENT_STYLES.meta,
            ...(achievement.unlocked ? ACHIEVEMENT_STYLES.unlockedMeta : {}),
          }}
        >
          <span>
            {achievement.unlocked
              ? achievement.unlock_time
                ? formatUnlockTime(achievement.unlock_time, lang)
                : t.achievementsUnlockedSuffix
              : t.achievementsNotUnlocked}
          </span>
          {rarityText && (
            <span style={rareLabel ? ACHIEVEMENT_STYLES.rareMeta : undefined}>
              • {rarityText}
              {rareLabel}
            </span>
          )}
        </div>
      </div>
    </div>
  );
}

export function PluginContent({
  lang,
  onLanguageChange,
  settings,
  onSettingsChange,
}: PluginContentProps) {
  const t = translations[lang];
  const [statusState, setStatusState] = useState<StatusState>({
    status: null,
    loading: true,
    error: false,
  });
  const [achievementsData, setAchievementsData] = useState<AchievementsResponse | null>(
    null,
  );
  const [achievementsLoading, setAchievementsLoading] = useState(true);
  const [achievementsRefreshing, setAchievementsRefreshing] = useState(false);
  const [achievementsRequestFailed, setAchievementsRequestFailed] = useState(false);
  const [filter, setFilter] = useState<AchievementFilter>("all");
  const [achievementsExpanded, setAchievementsExpanded] = useState(false);
  const [visibleAchievementCount, setVisibleAchievementCount] =
    useState(ACHIEVEMENT_PAGE_SIZE);
  const mounted = useRef(false);
  const statusRef = useRef<PluginStatus | null>(null);

  const refreshStatus = useCallback(async () => {
    setStatusState((current) => ({ ...current, loading: true, error: false }));

    try {
      const status = await getPluginStatus();
      statusRef.current = status;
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

  const loadAchievements = useCallback(async (isRefresh: boolean) => {
    if (isRefresh) {
      setAchievementsRefreshing(true);
    } else {
      setAchievementsLoading(true);
    }

    try {
      const response = await getAchievements();
      if (mounted.current) {
        setAchievementsData(response);
        setAchievementsRequestFailed(false);
      }
    } catch (error: unknown) {
      console.error("Failed to load achievements:", error);
      if (mounted.current) {
        setAchievementsRequestFailed(true);
      }
    } finally {
      if (mounted.current) {
        setAchievementsLoading(false);
        setAchievementsRefreshing(false);
      }
    }
  }, []);

  const pollStatus = useCallback(async () => {
    const previousStatus = statusRef.current;
    try {
      const status = await getPluginStatus();
      if (!mounted.current) {
        return;
      }
      statusRef.current = status;
      setStatusState({ status, loading: false, error: false });
      if (
        previousStatus &&
        previousStatus.active_client_id !== status.active_client_id
      ) {
        void loadAchievements(true);
      }
    } catch (error: unknown) {
      console.error("Failed to poll plugin status:", error);
    }
  }, [loadAchievements]);

  useEffect(() => {
    mounted.current = true;
    void refreshStatus();
    void loadAchievements(false);
    const listener = addEventListener<[data: AchievementEvent]>(
      ACHIEVEMENT_EVENT_NAME,
      (data) => {
        if (data.key) {
          const unlockTime = data.unlock_time ?? new Date().toISOString();
          setAchievementsData((current) => {
            if (!current) {
              return current;
            }
            return {
              ...current,
              game_title: data.game_title ?? current.game_title,
              achievements: current.achievements.map((achievement) =>
                achievement.key === data.key
                  ? {
                      ...achievement,
                      name: data.title || achievement.name,
                      description: data.description ?? achievement.description,
                      icon_url: data.icon_url || achievement.icon_url,
                      rarity: data.rarity ?? achievement.rarity,
                      unlocked: true,
                      unlock_time: unlockTime,
                    }
                  : achievement,
              ),
            };
          });
        }
        void loadAchievements(true);
      },
    );
    return () => {
      mounted.current = false;
      removeEventListener(ACHIEVEMENT_EVENT_NAME, listener);
    };
  }, [refreshStatus, loadAchievements]);

  useEffect(() => {
    const interval = window.setInterval(() => {
      void pollStatus();
    }, STATUS_POLL_INTERVAL_MS);
    return () => window.clearInterval(interval);
  }, [pollStatus]);

  const handleLanguageChange = async (language: Language) => {
    await onLanguageChange(language);
    void loadAchievements(true);
  };

  const triggerTestToast = () => {
    showAchievementToast(
      {
        key: "TEST_ACHIEVEMENT",
        title: t.testAchievementName,
        description: t.testAchievementDesc,
        rarity: 7.5,
        game_title: t.testGameName,
        unlocked_count: 7,
        total_count: 42,
      },
      lang,
      { ...settings, notificationsEnabled: true },
    );
  };

  const triggerCompletionTestToast = () => {
    showAchievementToast(
      {
        key: "TEST_COMPLETION",
        title: t.testAchievementName,
        description: t.testAchievementDesc,
        rarity: 1.2,
        game_title: t.testGameName,
        unlocked_count: 42,
        total_count: 42,
        completed: true,
      },
      lang,
      { ...settings, notificationsEnabled: true },
    );
  };

  const achievements = achievementsData?.achievements ?? [];
  const unlockedCount = achievements.filter(
    (achievement) => achievement.unlocked,
  ).length;
  const rareUnlockedCount = achievements.filter((achievement) =>
    isRareAchievement(achievement.rarity, achievement.unlocked),
  ).length;
  const progressPercent =
    achievements.length > 0 ? (unlockedCount / achievements.length) * 100 : 0;
  const sortedAchievements = [...achievements].sort((left, right) => {
    if (left.unlocked !== right.unlocked) {
      return left.unlocked ? -1 : 1;
    }
    if (left.unlocked && right.unlocked) {
      const leftTime = left.unlock_time ? Date.parse(left.unlock_time) || 0 : 0;
      const rightTime = right.unlock_time ? Date.parse(right.unlock_time) || 0 : 0;
      return rightTime - leftTime;
    }
    return 0;
  });
  const filteredAchievements = sortedAchievements.filter((achievement) => {
    if (filter === "unlocked") {
      return achievement.unlocked;
    }
    if (filter === "locked") {
      return !achievement.unlocked;
    }
    if (filter === "rare") {
      return isRareAchievement(achievement.rarity, true);
    }
    return true;
  });
  const filterLabel = {
    all: t.achievementsFilterAll,
    unlocked: t.achievementsFilterUnlocked,
    locked: t.achievementsFilterLocked,
    rare: t.achievementsFilterRare,
  }[filter];
  const cycleFilter = () => {
    const currentIndex = ACHIEVEMENT_FILTERS.indexOf(filter);
    const nextFilter =
      ACHIEVEMENT_FILTERS[(currentIndex + 1) % ACHIEVEMENT_FILTERS.length];
    setFilter(nextFilter);
    setVisibleAchievementCount(ACHIEVEMENT_PAGE_SIZE);
  };
  const completed = achievements.length > 0 && unlockedCount === achievements.length;
  const showStaleWarning =
    achievements.length > 0 &&
    (achievementsRequestFailed || achievementsData?.error === "fetch_failed");
  const visibleAchievements = filteredAchievements.slice(0, visibleAchievementCount);
  const remainingAchievements =
    filteredAchievements.length - visibleAchievements.length;

  const toggleAchievements = () => {
    if (achievementsExpanded) {
      setVisibleAchievementCount(ACHIEVEMENT_PAGE_SIZE);
    }
    setAchievementsExpanded((expanded) => !expanded);
  };

  return (
    <>
      <PanelSection title={t.achievementsTitle}>
        {achievementsLoading ? (
          <PanelSectionRow>
            <div style={ACHIEVEMENT_STYLES.message}>{t.achievementsLoading}</div>
          </PanelSectionRow>
        ) : achievementsData?.error === "no_active_game" ? (
          <PanelSectionRow>
            <div style={ACHIEVEMENT_STYLES.message}>{t.achievementsNoGame}</div>
          </PanelSectionRow>
        ) : achievementsRequestFailed && !achievementsData ? (
          <PanelSectionRow>
            <div style={STATUS_STYLES.warning}>{t.achievementsError}</div>
          </PanelSectionRow>
        ) : achievementsData ? (
          achievements.length > 0 ? (
            <>
              <PanelSectionRow>
                <div style={{ width: "100%" }}>
                  <div style={ACHIEVEMENT_STYLES.progressHeader}>
                    <div
                      style={{
                        ...ACHIEVEMENT_STYLES.progressRing,
                        background: `conic-gradient(${
                          completed ? STATUS_COLORS.gold : STATUS_COLORS.active
                        } ${progressPercent}%, rgba(255, 255, 255, 0.16) 0)`,
                      }}
                    >
                      <div style={ACHIEVEMENT_STYLES.progressRingInner}>
                        {Math.round(progressPercent)}%
                      </div>
                    </div>
                    <div style={ACHIEVEMENT_STYLES.progressDetails}>
                      {achievementsData.game_title && (
                        <div style={ACHIEVEMENT_STYLES.gameTitle}>
                          {achievementsData.game_title}
                        </div>
                      )}
                      <div style={ACHIEVEMENT_STYLES.summaryRow}>
                        <span>
                          {unlockedCount} / {achievements.length}{" "}
                          {t.achievementsUnlockedSuffix}
                          {completed && (
                            <span style={ACHIEVEMENT_STYLES.completedBadge}>
                              {t.achievementsCompleted}
                            </span>
                          )}
                        </span>
                      </div>
                      {rareUnlockedCount > 0 && (
                        <div style={ACHIEVEMENT_STYLES.rareSummary}>
                          {t.achievementsRareCount.replace(
                            "{count}",
                            String(rareUnlockedCount),
                          )}
                        </div>
                      )}
                    </div>
                  </div>
                </div>
              </PanelSectionRow>
              {showStaleWarning && (
                <PanelSectionRow>
                  <div style={STATUS_STYLES.warning}>{t.achievementsStale}</div>
                </PanelSectionRow>
              )}
              <PanelSectionRow>
                <ButtonItem layout="below" onClick={toggleAchievements}>
                  {achievementsExpanded
                    ? t.achievementsHide
                    : `${t.achievementsShow} (${achievements.length})`}
                </ButtonItem>
              </PanelSectionRow>
              {achievementsExpanded && (
                <>
                  <PanelSectionRow>
                    <ButtonItem layout="below" onClick={cycleFilter}>
                      {`${t.achievementsFilter}: ${filterLabel}`}
                    </ButtonItem>
                  </PanelSectionRow>
                  {visibleAchievements.length > 0 ? (
                    visibleAchievements.map((achievement) => (
                      <PanelSectionRow key={achievement.key}>
                        <Field
                          focusable
                          padding="none"
                          bottomSeparator="none"
                          childrenLayout="below"
                        >
                          <div style={ACHIEVEMENT_STYLES.achievementRow}>
                            <AchievementRow achievement={achievement} lang={lang} />
                          </div>
                        </Field>
                      </PanelSectionRow>
                    ))
                  ) : (
                    <PanelSectionRow>
                      <div style={ACHIEVEMENT_STYLES.message}>
                        {t.achievementsFilterEmpty}
                      </div>
                    </PanelSectionRow>
                  )}
                  {remainingAchievements > 0 && (
                    <PanelSectionRow>
                      <ButtonItem
                        layout="below"
                        onClick={() =>
                          setVisibleAchievementCount(
                            (count) => count + ACHIEVEMENT_PAGE_SIZE,
                          )
                        }
                      >
                        {`${t.achievementsShowMore} (${remainingAchievements})`}
                      </ButtonItem>
                    </PanelSectionRow>
                  )}
                  <PanelSectionRow>
                    <ButtonItem layout="below" onClick={toggleAchievements}>
                      {t.achievementsHide}
                    </ButtonItem>
                  </PanelSectionRow>
                </>
              )}
            </>
          ) : (
            <PanelSectionRow>
              <div style={ACHIEVEMENT_STYLES.message}>
                {achievementsData.error === "fetch_failed" || achievementsRequestFailed
                  ? t.achievementsError
                  : t.achievementsEmpty}
              </div>
            </PanelSectionRow>
          )
        ) : (
          <PanelSectionRow>
            <div style={STATUS_STYLES.warning}>{t.achievementsError}</div>
          </PanelSectionRow>
        )}
        {!achievementsLoading && achievementsData?.error !== "no_active_game" && (
          <PanelSectionRow>
            <ButtonItem
              layout="below"
              disabled={achievementsLoading || achievementsRefreshing}
              onClick={() => void loadAchievements(true)}
            >
              {achievementsRefreshing
                ? t.achievementsRefreshing
                : t.achievementsRefresh}
            </ButtonItem>
          </PanelSectionRow>
        )}
      </PanelSection>

      <PanelSection title={t.settingsTitle}>
        <PanelSectionRow>
          <DropdownItem
            label={t.languageLabel}
            rgOptions={languageOptions}
            selectedOption={lang}
            onChange={(option) => void handleLanguageChange(option.data)}
          />
        </PanelSectionRow>
        <PanelSectionRow>
          <ToggleField
            label={t.notificationsEnabledLabel}
            description={t.notificationsEnabledDesc}
            checked={settings.notificationsEnabled}
            onChange={(checked) =>
              onSettingsChange({ ...settings, notificationsEnabled: checked })
            }
          />
        </PanelSectionRow>
        <PanelSectionRow>
          <ToggleField
            label={t.soundEnabledLabel}
            description={t.soundEnabledDesc}
            checked={settings.soundEnabled}
            disabled={!settings.notificationsEnabled}
            onChange={(checked) =>
              onSettingsChange({ ...settings, soundEnabled: checked })
            }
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
        <PanelSectionRow>
          <ButtonItem layout="below" onClick={triggerCompletionTestToast}>
            {t.testCompletionButton}
          </ButtonItem>
        </PanelSectionRow>
      </PanelSection>
    </>
  );
}
