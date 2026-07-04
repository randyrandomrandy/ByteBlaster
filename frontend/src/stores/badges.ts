import { defineStore } from "pinia";
import { computed, ref } from "vue";

import { api } from "@/api";
import type { BadgeDefOut, MeBadgesOut, MemberOut } from "@/api";

export const ROMAN = ["", "I", "II", "III", "IV", "V", "VI"] as const;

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

  return {
    catalog,
    mine,
    members,
    byKey,
    loadCatalog,
    refreshMine,
    refreshMembers,
  };
});
