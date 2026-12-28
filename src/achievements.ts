/** Achievements unlocked by fewer than this percentage of players get Steam-style rare styling. */
export const RARE_ACHIEVEMENT_PERCENT = 10;

export function normalizeRarityPercent(
  rarity: number | null | undefined,
): number | null {
  if (rarity == null || !Number.isFinite(rarity) || rarity < 0 || rarity > 100) {
    return null;
  }
  return Math.round(rarity * 10) / 10;
}

export function formatRarityPercent(rarity: number | null | undefined): string | null {
  const normalized = normalizeRarityPercent(rarity);
  return normalized == null ? null : `${normalized}%`;
}

export function isRareAchievement(
  rarity: number | null | undefined,
  unlocked: boolean,
): boolean {
  const normalized = normalizeRarityPercent(rarity);
  return unlocked && normalized !== null && normalized < RARE_ACHIEVEMENT_PERCENT;
}
