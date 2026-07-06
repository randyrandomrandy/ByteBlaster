<template>
  <div class="event-sounds">
    <p class="mb-3">
      Attach a sound to a system event. It plays on every connected client when
      the event happens. Choose <em>— none —</em> (or Unset) to disable an event.
    </p>
    <p v-if="!isSuperadmin" class="help mb-3">
      Read-only — only the superadmin can change event sounds.
    </p>
    <b-notification
      v-if="store.error"
      type="is-danger"
      role="alert"
      :closable="false"
    >
      {{ store.error }}
    </b-notification>

    <table class="table is-fullwidth is-hoverable">
      <thead>
        <tr>
          <th>Event</th>
          <th>Sound</th>
        </tr>
      </thead>
      <tbody>
        <tr v-for="row in store.items" :key="row.event_type">
          <td class="event-label">{{ LABELS[row.event_type] ?? row.event_type }}</td>
          <td>
            <b-select
              v-if="isSuperadmin"
              expanded
              size="is-small"
              placeholder="— none —"
              :model-value="row.sound_id ?? null"
              @update:model-value="(v: number | null) => store.set(row.event_type, v)"
            >
              <option :value="null">— none —</option>
              <option v-for="s in sounds.sortedByName" :key="s.id" :value="s.id">
                {{ s.display_name }}
              </option>
            </b-select>
            <span v-else>{{ row.sound_display_name ?? "—" }}</span>
          </td>
        </tr>
      </tbody>
    </table>
  </div>
</template>

<script setup lang="ts">
import { onMounted } from "vue";
import { storeToRefs } from "pinia";

import { useEventSoundsStore } from "@/stores/eventSounds";
import { useSoundsStore } from "@/stores/sounds";
import { useUserStore } from "@/stores/user";

const LABELS: Record<string, string> = {
  user_banned: "User banned",
  user_unbanned: "User unbanned",
  badge_earned: "Badge earned",
  user_online: "User online",
  user_offline: "User offline",
};

const store = useEventSoundsStore();
const sounds = useSoundsStore();
const { isSuperadmin } = storeToRefs(useUserStore());

onMounted(async () => {
  await store.fetch();
  if (sounds.sounds.length === 0) await sounds.refresh();
});
</script>

<style scoped>
.event-label {
  font-weight: 600;
  white-space: nowrap;
}
</style>
