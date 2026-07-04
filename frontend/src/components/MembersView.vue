<template>
  <div class="members-view">
    <div class="members-header">
      <div>
        <h2 class="title is-4 mb-0">Members</h2>
        <p class="has-text-grey">Everyone on the board and the badges they've earned.</p>
      </div>
      <button class="button is-warning is-light" @click="catalogOpen = true">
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
            </div>
          </div>
        </div>
        <div v-if="secretCount" class="catalog-secret">
          <b-icon icon="help-circle" size="is-medium" class="catalog-icon" />
          <div class="catalog-body">
            <span class="catalog-name">{{ secretCount }} secret badge{{ secretCount === 1 ? "" : "s" }}</span>
            <span class="catalog-desc has-text-grey">Hidden — earn them to reveal what they are.</span>
          </div>
        </div>
        </div>
      </div>
    </b-modal>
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
const normalBadges = computed(() => catalog.value.filter((b) => !b.secret));
const secretCount = computed(() => catalog.value.filter((b) => b.secret).length);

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
  // Distinct badge keys (highest tier collapsed).
  return new Set(m.badges.map((b) => b.badge_key)).size;
}

// Highest earned tier per key, resolved against the catalog for icon/name.
function highestByKey(m: MemberOut): { key: string; tier: number; earned_at: string }[] {
  const best = new Map<string, { key: string; tier: number; earned_at: string }>();
  for (const b of m.badges) {
    const cur = best.get(b.badge_key);
    if (!cur || b.tier > cur.tier) {
      best.set(b.badge_key, { key: b.badge_key, tier: b.tier, earned_at: b.earned_at });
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

function detailBadges(m: MemberOut): { key: string; name: string; icon: string; tier: number; earned_at: string }[] {
  return highestByKey(m)
    .map((b) => {
      const def = byKey.value[b.key];
      if (!def) return null;
      return { key: b.key, name: def.name, icon: def.icon, tier: b.tier, earned_at: b.earned_at };
    })
    .filter(
      (x): x is { key: string; name: string; icon: string; tier: number; earned_at: string } =>
        x !== null,
    )
    .sort((a, b) => +new Date(b.earned_at) - +new Date(a.earned_at));
}

onMounted(async () => {
  await badges.loadCatalog();
  await badges.refreshMembers();
});
</script>

<style scoped>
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
</style>
