<template>
  <div class="members-layout">
  <div class="members-view">
    <div class="members-header">
      <div>
        <h2 class="title is-4 mb-0">Members</h2>
        <p class="has-text-grey">Everyone on the board and the badges they've earned.</p>
      </div>
      <button class="button is-warning is-light" @click="showSpoiler = false; catalogOpen = true">
        <b-icon icon="trophy-outline" size="is-small" class="mr-1" />
        See all available badges
      </button>
    </div>

    <div v-if="members.length" class="member-grid">
      <button
        v-for="m in members"
        :key="m.id"
        class="member-card"
        @click="selected = m"
      >
        <div class="member-head">
          <b-icon icon="account-circle" size="is-medium" class="member-avatar" />
          <span class="member-name">{{ m.username }}</span>
        </div>
        <div class="member-roles">
          <span v-if="m.is_superadmin" class="tag is-warning is-light">superadmin</span>
          <span v-else-if="m.is_admin" class="tag is-success">admin</span>
          <span v-if="m.is_mutemaster" class="tag is-info is-light">mutemaster</span>
        </div>
        <div class="member-badges">
          <b-icon
            v-for="b in topBadges(m)"
            :key="b.key"
            :icon="b.icon"
            size="is-small"
            class="member-badge-icon"
            :title="b.label"
          />
          <span v-if="!topBadges(m).length" class="has-text-grey is-size-7">No badges yet</span>
        </div>
        <span class="member-since has-text-grey is-size-7">
          {{ badgeCount(m) }} badge{{ badgeCount(m) === 1 ? "" : "s" }} · since {{ formatDate(m.created_at) }}
        </span>
      </button>
    </div>
    <p v-else class="has-text-grey">Loading members…</p>

    <b-modal v-model="modalOpen" :width="480" scroll="keep">
      <div v-if="selected" class="box member-detail">
        <h3 class="title is-5">{{ selected.username }}</h3>
        <p class="has-text-grey is-size-7 mb-4">Member since {{ formatDate(selected.created_at) }}</p>
        <div v-if="detailBadges(selected).length" class="detail-list">
          <div v-for="b in detailBadges(selected)" :key="b.key + b.tier" class="detail-row">
            <b-icon :icon="b.icon" size="is-small" class="mr-2" />
            <span class="detail-name">
              {{ b.name }}
              <span v-if="b.tier > 0" class="badge-tier">{{ tierLabel(b.tier) }}</span>
              <span v-if="b.is_first" class="first-badge" title="First to earn this — bonus point">
                <b-icon icon="medal" size="is-small" /> First
              </span>
            </span>
            <span class="detail-date has-text-grey is-size-7">{{ formatDate(b.earned_at) }}</span>
          </div>
        </div>
        <p v-else class="has-text-grey">No badges earned yet.</p>
      </div>
    </b-modal>

    <b-modal v-model="catalogOpen" :width="560" scroll="keep">
      <div class="box catalog-box">
        <h3 class="title is-5">All available badges</h3>
        <p class="has-text-grey is-size-7 mb-4">
          Tiered badges level up as you go — higher tiers need more.
        </p>
        <div class="catalog-scroll">
        <div class="catalog-list">
          <div v-for="b in normalBadges" :key="b.key" class="catalog-row">
            <b-icon :icon="b.icon" size="is-medium" class="catalog-icon" />
            <div class="catalog-body">
              <span class="catalog-name">{{ b.name }}</span>
              <span class="catalog-desc has-text-grey">{{ b.description }}</span>
              <div v-if="b.tiers && b.tiers.length" class="catalog-tiers">
                <span v-for="(threshold, i) in b.tiers" :key="i" class="catalog-tier">
                  <span class="badge-tier">{{ tierLabel(i + 1) }}</span>
                  {{ threshold }}{{ b.key === 'veteran' ? 'd' : '' }}
                </span>
              </div>
              <span v-else class="catalog-oneshot has-text-grey is-size-7">One-off — do it once.</span>
              <span v-if="b.first_earner" class="catalog-first is-size-7">
                <b-icon icon="medal" size="is-small" /> First earned by {{ b.first_earner }}
              </span>
            </div>
          </div>
        </div>
        <div v-if="secretCount" class="catalog-secret">
          <b-icon icon="help-circle" size="is-medium" class="catalog-icon" />
          <div class="catalog-body">
            <span class="catalog-name">{{ secretCount }} secret badge{{ secretCount === 1 ? "" : "s" }}</span>
            <span class="catalog-desc has-text-grey">Hidden — earn them to reveal what they are.</span>
            <a v-if="!showSpoiler" class="catalog-spoiler-link is-size-7" @click="showSpoiler = true">
              Give me a spoiler — show names only
            </a>
            <ul v-else class="catalog-spoiler-names">
              <li v-for="b in secretBadges" :key="b.key">{{ b.name }}</li>
            </ul>
          </div>
        </div>
        </div>
      </div>
    </b-modal>
  </div>

  <aside class="members-sidebar">
    <div class="leaders-panel">
      <h3 class="leaders-title">
        <b-icon icon="trophy" size="is-small" class="mr-1" />
        Badge Leaders
      </h3>
      <ol v-if="topMembers.length" class="leaders-list">
        <li
          v-for="(m, i) in topMembers"
          :key="m.id"
          class="leader-row"
          :class="{ 'is-leader': i === 0, 'is-second': i === 1 }"
          @click="selected = m"
        >
          <span class="leader-rank">{{ i + 1 }}</span>
          <span class="leader-name">{{ m.username }}</span>
          <span v-if="i === 0" class="tag is-warning leader-tag">Leader</span>
          <span v-else-if="i === 1" class="tag is-light leader-tag">Second</span>
          <span class="leader-count">
            {{ badgeCount(m) }} <b-icon icon="medal" size="is-small" />
          </span>
        </li>
      </ol>
      <p v-else class="has-text-grey is-size-7">No members yet.</p>
    </div>
  </aside>
  </div>
</template>

<script setup lang="ts">
import { computed, onMounted, ref } from "vue";
import { storeToRefs } from "pinia";

import type { MemberOut } from "@/api";
import { useBadgesStore, tierLabel } from "@/stores/badges";

const badges = useBadgesStore();
const { members, byKey, catalog } = storeToRefs(badges);

const catalogOpen = ref(false);
const showSpoiler = ref(false);
const normalBadges = computed(() => catalog.value.filter((b) => !b.secret));
const secretBadges = computed(() => catalog.value.filter((b) => b.secret));
const secretCount = computed(() => secretBadges.value.length);

const selected = ref<MemberOut | null>(null);
const modalOpen = computed({
  get: () => selected.value !== null,
  set: (v: boolean) => {
    if (!v) selected.value = null;
  },
});

function formatDate(iso: string): string {
  return new Date(iso).toLocaleDateString();
}

function badgeCount(m: MemberOut): number {
  // Tier-weighted: each earned tier is its own row, so reaching uploader L2
  // (tier 1 + tier 2 rows) counts as 2. One-shot badges (single tier-0 row)
  // count as 1. Each badge this member earned FIRST is worth a bonus point.
  const firstBonus = m.badges.filter((b) => b.is_first).length;
  return m.badges.length + firstBonus;
}

// Top 5 members by distinct badge count; ties broken by earliest join.
const topMembers = computed(() =>
  [...members.value]
    .filter((m) => badgeCount(m) > 0)
    .sort(
      (a, b) =>
        badgeCount(b) - badgeCount(a) ||
        +new Date(a.created_at) - +new Date(b.created_at),
    )
    .slice(0, 5),
);

// Highest earned tier per key, resolved against the catalog for icon/name.
function highestByKey(
  m: MemberOut,
): { key: string; tier: number; earned_at: string; is_first: boolean }[] {
  const best = new Map<string, { key: string; tier: number; earned_at: string; is_first: boolean }>();
  for (const b of m.badges) {
    const cur = best.get(b.badge_key);
    if (!cur || b.tier > cur.tier) {
      best.set(b.badge_key, {
        key: b.badge_key,
        tier: b.tier,
        earned_at: b.earned_at,
        is_first: b.is_first,
      });
    }
  }
  return [...best.values()];
}

function topBadges(m: MemberOut): { key: string; icon: string; label: string }[] {
  return highestByKey(m)
    .map((b) => {
      const def = byKey.value[b.key];
      if (!def) return null;
      const label = b.tier > 0 ? `${def.name} ${tierLabel(b.tier)}` : def.name;
      return { key: b.key, icon: def.icon, label };
    })
    .filter((x): x is { key: string; icon: string; label: string } => x !== null)
    .slice(0, 8);
}

function detailBadges(
  m: MemberOut,
): { key: string; name: string; icon: string; tier: number; earned_at: string; is_first: boolean }[] {
  return highestByKey(m)
    .map((b) => {
      const def = byKey.value[b.key];
      if (!def) return null;
      return {
        key: b.key,
        name: def.name,
        icon: def.icon,
        tier: b.tier,
        earned_at: b.earned_at,
        is_first: b.is_first,
      };
    })
    .filter(
      (
        x,
      ): x is {
        key: string;
        name: string;
        icon: string;
        tier: number;
        earned_at: string;
        is_first: boolean;
      } => x !== null,
    )
    .sort((a, b) => +new Date(b.earned_at) - +new Date(a.earned_at));
}

onMounted(async () => {
  await badges.loadCatalog();
  await badges.refreshMembers();
});
</script>

<style scoped>
.members-layout {
  display: grid;
  grid-template-columns: 1fr;
  gap: 1.5rem;
  align-items: start;
}
@media (min-width: 1024px) {
  .members-layout {
    grid-template-columns: 1fr 280px;
  }
}
.members-sidebar {
  display: flex;
  flex-direction: column;
  gap: 1rem;
}
.leaders-panel {
  background: var(--bulma-scheme-main-bis, white);
  border-radius: 8px;
  padding: 1.25rem;
  box-shadow: 0 1px 3px rgba(0, 0, 0, 0.08);
  position: sticky;
  top: 1rem;
}
.leaders-title {
  display: flex;
  align-items: center;
  font-weight: 700;
  font-size: 1.05rem;
  margin-bottom: 0.9rem;
}
.leaders-list {
  list-style: none;
  margin: 0;
  padding: 0;
  display: flex;
  flex-direction: column;
  gap: 0.4rem;
}
.leader-row {
  display: flex;
  align-items: center;
  gap: 0.5rem;
  padding: 0.4rem 0.5rem;
  border-radius: 8px;
  cursor: pointer;
  transition: background 0.15s ease;
}
.leader-row:hover {
  background: var(--bulma-scheme-main-ter, rgba(0, 0, 0, 0.04));
}
.leader-row.is-leader {
  background: rgba(255, 207, 64, 0.18);
}
.leader-row.is-second {
  background: rgba(0, 0, 0, 0.05);
}
.leader-rank {
  flex: 0 0 1.4rem;
  text-align: center;
  font-weight: 700;
  color: var(--bulma-text-weak, #888);
}
.leader-row.is-leader .leader-rank {
  color: #d9a400;
}
.leader-name {
  font-weight: 600;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}
.leader-tag {
  flex: 0 0 auto;
  font-size: 0.65rem;
  height: auto;
  padding: 0.1rem 0.4rem;
}
.leader-count {
  margin-left: auto;
  display: inline-flex;
  align-items: center;
  gap: 0.15rem;
  font-variant-numeric: tabular-nums;
  color: #d9a400;
  font-weight: 700;
}
.members-view {
  background: var(--bulma-scheme-main-bis, white);
  border-radius: 8px;
  padding: 1.5rem;
  box-shadow: 0 1px 3px rgba(0, 0, 0, 0.08);
}
.members-header {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  flex-wrap: wrap;
  gap: 0.75rem;
  margin-bottom: 1.25rem;
}
.member-grid {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(13rem, 1fr));
  gap: 0.9rem;
}
.catalog-box {
  display: flex;
  flex-direction: column;
  max-height: 650px;
}
/* Header stays put; the list below scrolls within the fixed height. */
.catalog-box > .title,
.catalog-box > p {
  flex: 0 0 auto;
}
.catalog-scroll {
  flex: 1 1 auto;
  min-height: 0;
  overflow-y: auto;
  padding-right: 0.5rem;
}
.catalog-list {
  display: flex;
  flex-direction: column;
  gap: 0.9rem;
}
.catalog-row,
.catalog-secret {
  display: flex;
  align-items: flex-start;
  gap: 0.75rem;
}
.catalog-secret {
  margin-top: 1rem;
  padding-top: 1rem;
  border-top: 1px dashed var(--bulma-border, rgba(0, 0, 0, 0.15));
}
.catalog-spoiler-link {
  margin-top: 0.35rem;
  cursor: pointer;
  align-self: flex-start;
}
.catalog-spoiler-names {
  margin: 0.35rem 0 0;
  padding-left: 1.1rem;
  list-style: disc;
}
.catalog-spoiler-names li {
  font-weight: 600;
}
.catalog-icon {
  flex: 0 0 auto;
  color: #d9a400;
}
.catalog-body {
  display: flex;
  flex-direction: column;
  gap: 0.15rem;
}
.catalog-name {
  font-weight: 700;
}
.catalog-desc {
  font-size: 0.8rem;
}
.catalog-tiers {
  display: flex;
  flex-wrap: wrap;
  gap: 0.5rem;
  margin-top: 0.2rem;
  font-size: 0.8rem;
  font-variant-numeric: tabular-nums;
}
.catalog-tier {
  display: inline-flex;
  align-items: center;
  gap: 0.25rem;
}
.member-card {
  display: flex;
  flex-direction: column;
  gap: 0.4rem;
  padding: 1rem;
  border-radius: 10px;
  border: 1px solid var(--bulma-border, rgba(0, 0, 0, 0.1));
  background: var(--bulma-scheme-main-ter, rgba(0, 0, 0, 0.04));
  cursor: pointer;
  text-align: left;
  color: inherit;
  transition: border-color 0.15s ease;
}
.member-card:hover {
  border-color: #ffcf40;
}
.member-head {
  display: flex;
  align-items: center;
  gap: 0.4rem;
}
.member-name {
  font-weight: 700;
  font-size: 1.05rem;
}
.member-roles {
  display: flex;
  flex-wrap: wrap;
  gap: 0.25rem;
  min-height: 1.2rem;
}
.member-badges {
  display: flex;
  flex-wrap: wrap;
  gap: 0.25rem;
  min-height: 1.5rem;
}
.member-badge-icon {
  color: #d9a400;
}
.detail-row {
  display: flex;
  align-items: center;
  padding: 0.3rem 0;
  border-bottom: 1px solid var(--bulma-border, rgba(0, 0, 0, 0.08));
}
.detail-name {
  font-weight: 600;
}
.detail-date {
  margin-left: auto;
}
.badge-tier {
  display: inline-block;
  margin-left: 0.15rem;
  padding: 0 0.35rem;
  border-radius: 6px;
  background: #ffcf40;
  color: #3a2e00;
  font-size: 0.75rem;
}
.first-badge {
  display: inline-flex;
  align-items: center;
  gap: 0.1rem;
  margin-left: 0.35rem;
  padding: 0 0.35rem;
  border-radius: 6px;
  background: linear-gradient(90deg, #ffd700, #ffb300);
  color: #4a3500;
  font-size: 0.72rem;
  font-weight: 700;
}
.catalog-first {
  display: inline-flex;
  align-items: center;
  gap: 0.15rem;
  margin-top: 0.15rem;
  color: #c08a00;
  font-weight: 600;
}
</style>
