import { defineStore } from "pinia";
import { computed, ref } from "vue";

import { api } from "@/api";
import type { BadgeDefOut, MeBadgesOut, MemberOut } from "@/api";
import type { Skin } from "@/stores/theme";

export const ROMAN = ["", "I", "II", "III", "IV", "V", "VI"] as const;

// Client-awardable easter-egg badges (must match the backend BadgeActionIn whitelist).
export type SecretBadge =
  | "radio_silence"
  | "to_eleven"
  | "deep_thought"
  | "silent_runner"
  | "cheat_code"
  | "superhacker"
  | "party_animal";

export function tierLabel(tier: number): string {
  return ROMAN[tier] ?? String(tier);
}

export const useBadgesStore = defineStore("badges", () => {
  const catalog = ref<BadgeDefOut[]>([]);
  const mine = ref<MeBadgesOut | null>(null);
  const members = ref<MemberOut[]>([]);

  const byKey = computed<Record<string, BadgeDefOut>>(() => {
    const m: Record<string, BadgeDefOut> = {};
    for (const b of catalog.value) m[b.key] = b;
    return m;
  });

  async function loadCatalog(): Promise<void> {
    if (catalog.value.length) return;
    const { data } = await api.GET("/api/badges");
    if (data) catalog.value = data;
  }

  async function refreshMine(): Promise<void> {
    const { data } = await api.GET("/api/me/badges");
    if (data) mine.value = data;
  }

  async function refreshMembers(): Promise<void> {
    const { data } = await api.GET("/api/members");
    if (data) members.value = data;
  }

  // Report client-only actions (theme skin / mute) so their badges can be
  // awarded server-side. Fire-and-forget; failures (incl. 429) are ignored —
  // a badge is cosmetic and the report is retried on the next action anyway.
  const reportedSkins = new Set<string>();
  let reportedMute = false;
  let reportedHack = false;

  async function reportSkin(skin: Skin): Promise<void> {
    if (reportedSkins.has(skin)) return; // dedupe client-side to spare the limiter
    reportedSkins.add(skin);
    try {
      await api.POST("/api/badges/action", { body: { action: "skin_used", skin } });
    } catch {
      reportedSkins.delete(skin);
    }
  }

  async function reportMute(): Promise<void> {
    if (reportedMute) return;
    reportedMute = true;
    try {
      await api.POST("/api/badges/action", { body: { action: "mute_used" } });
    } catch {
      reportedMute = false;
    }
  }

  async function reportHack(): Promise<void> {
    if (reportedHack) return;
    reportedHack = true;
    try {
      await api.POST("/api/badges/action", { body: { action: "hack_used" } });
    } catch {
      reportedHack = false;
    }
  }

  // Generic reporter for the easter-egg one-shot badges (whitelisted server-side).
  const reportedSecret = new Set<string>();

  async function reportSecret(badge: SecretBadge): Promise<void> {
    if (reportedSecret.has(badge)) return;
    reportedSecret.add(badge);
    try {
      await api.POST("/api/badges/action", { body: { action: "secret", badge } });
    } catch {
      reportedSecret.delete(badge);
    }
  }

  // Silent Runner: fire 10 plays while locally muted, then report once.
  let mutedPlays = 0;
  function reportMutedPlay(): void {
    if (reportedSecret.has("silent_runner")) return;
    mutedPlays += 1;
    if (mutedPlays >= 10) reportSecret("silent_runner");
  }

  return {
    catalog,
    mine,
    members,
    byKey,
    loadCatalog,
    refreshMine,
    refreshMembers,
    reportSkin,
    reportMute,
    reportHack,
    reportSecret,
    reportMutedPlay,
  };
});
