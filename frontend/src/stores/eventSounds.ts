import { defineStore } from "pinia";
import { ref } from "vue";

import { api } from "@/api";
import type { EventSoundOut } from "@/api";

export const useEventSoundsStore = defineStore("eventSounds", () => {
  const items = ref<EventSoundOut[]>([]);
  const error = ref<string | null>(null);

  async function fetch(): Promise<void> {
    const { data, response } = await api.GET("/api/event-sounds");
    if (data) {
      items.value = data;
      error.value = null;
    } else if (response.status === 403) {
      error.value = "Admin privileges required.";
    }
  }

  /** Set or unset (soundId = null) the sound for an event. Superadmin only. */
  async function set(eventType: string, soundId: number | null): Promise<boolean> {
    const { data, response } = await api.PUT("/api/event-sounds/{event_type}", {
      params: { path: { event_type: eventType } },
      body: { sound_id: soundId },
    });
    if (data) {
      const idx = items.value.findIndex((i) => i.event_type === eventType);
      if (idx >= 0) items.value[idx] = data;
      error.value = null;
      return true;
    }
    error.value = response.status === 403 ? "Superadmin privileges required." : "Failed.";
    return false;
  }

  return { items, error, fetch, set };
});
