<template>
  <transition name="stamp-fade">
    <div v-if="visible" class="stamp-overlay" aria-hidden="true">
      <div class="stamp">CLASSIFIED</div>
    </div>
  </transition>
</template>

<script setup lang="ts">
import { ref, watch } from "vue";
import { govPulse } from "@/composables/useHack";

// Government hack effect: slams a big CLASSIFIED stamp for ~1.2s.
// Fires whenever govPulse is bumped by the `h` shortcut.
const visible = ref(false);
let timer: ReturnType<typeof setTimeout> | null = null;

watch(govPulse, () => {
  if (timer !== null) clearTimeout(timer);
  visible.value = true;
  timer = setTimeout(() => (visible.value = false), 1200);
});
</script>

<style scoped>
.stamp-overlay {
  position: fixed;
  inset: 0;
  z-index: 10001;
  display: flex;
  align-items: center;
  justify-content: center;
  pointer-events: none;
}
.stamp {
  color: #a01818;
  font-family: "Georgia", serif;
  font-weight: 700;
  font-size: 4rem;
  letter-spacing: 0.25rem;
  text-transform: uppercase;
  border: 6px solid #a01818;
  padding: 0.4rem 1.5rem;
  opacity: 0.9;
  transform: rotate(-8deg);
  animation: stamp-slam 0.4s ease-out;
  text-shadow: 0 0 2px rgba(160, 24, 24, 0.4);
}
@keyframes stamp-slam {
  0% {
    opacity: 0;
    transform: rotate(-8deg) scale(2.6);
  }
  70% {
    opacity: 0.9;
    transform: rotate(-8deg) scale(0.9);
  }
  100% {
    opacity: 0.9;
    transform: rotate(-8deg) scale(1);
  }
}
.stamp-fade-enter-active,
.stamp-fade-leave-active {
  transition: opacity 0.3s ease;
}
.stamp-fade-enter-from,
.stamp-fade-leave-to {
  opacity: 0;
}
</style>
