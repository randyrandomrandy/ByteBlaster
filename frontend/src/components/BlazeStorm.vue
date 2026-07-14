<template>
  <div class="blaze-storm" aria-hidden="true">
    <div class="blaze-burst" />
    <div class="blaze-watermark">420</div>
    <div class="blaze-shades">😎</div>
    <img class="blaze-doge" src="/assets/blazecore-doge.png" alt="" />
    <div class="blaze-joint"><span /></div>
    <div class="blaze-banner blaze-banner--left">BLAZE IT</div>
    <div class="blaze-banner blaze-banner--right">+100</div>
    <div class="blaze-events">
      <div
        v-for="event in events"
        :key="event.id"
        class="blaze-event"
        :class="[`blaze-event--${event.kind}`, { 'is-flipped': event.flipped }]"
        :style="event.style"
      >
        <template v-if="event.kind === 'airhorn'">
          <img
            class="blaze-event__airhorn"
            src="/assets/blazecore-airhorn.png"
            alt=""
          />
          <span class="blaze-event__sound-waves">)))</span>
        </template>
        <div v-else-if="event.kind === 'scope'" class="blaze-event__scope">
          <span>NO SCOPE</span>
        </div>
        <div v-else-if="event.kind === 'glasses'" class="blaze-event__glasses">
          <i /><b /><i />
        </div>
        <div v-else-if="event.kind === 'nyan'" class="blaze-event__nyan">
          <span class="blaze-event__rainbow" />
          <img src="/assets/blazecore-nyan-v2.png" alt="" />
        </div>
        <img
          v-else-if="event.kind === 'rifle'"
          class="blaze-event__rifle"
          src="/assets/blazecore-rifle.png"
          alt=""
        />
        <img
          v-else-if="event.kind === 'energy'"
          class="blaze-event__energy"
          src="/assets/blazecore-energy.png"
          alt=""
        />
        <div v-else class="blaze-event__meme-text">
          {{ event.kind === "headshot" ? "BOOOOM HEADSHOT" : "69" }}
        </div>
      </div>
    </div>
    <span
      v-for="particle in particles"
      :key="particle.id"
      class="blaze-particle"
      :style="particle.style"
    >{{ particle.glyph }}</span>
  </div>
</template>

<script setup lang="ts">
import { onBeforeUnmount, onMounted, ref, watch, type CSSProperties } from "vue";
import { blazePulse } from "@/composables/useHack";

const GLYPHS = ["🔥", "🌿", "💨", "420"];

type EventKind =
  | "airhorn"
  | "scope"
  | "glasses"
  | "nyan"
  | "rifle"
  | "energy"
  | "headshot"
  | "sixtynine";
interface MontageEvent {
  id: number;
  kind: EventKind;
  flipped: boolean;
  style: CSSProperties;
}

const events = ref<MontageEvent[]>([]);
let nextEventId = 0;
let spawnTimer: number | null = null;
const removalTimers = new Set<number>();

function randomKind(): EventKind {
  const roll = Math.random();
  if (roll < 0.2) return "airhorn";
  if (roll < 0.34) return "scope";
  if (roll < 0.48) return "glasses";
  if (roll < 0.62) return "nyan";
  if (roll < 0.74) return "rifle";
  if (roll < 0.84) return "energy";
  if (roll < 0.93) return "headshot";
  return "sixtynine";
}

function spawn(kind = randomKind()): void {
  const id = nextEventId++;
  const flipped = Math.random() > 0.5;
  const duration =
    kind === "nyan"
      ? 4400 + Math.random() * 1600
      : kind === "glasses"
        ? 1800
        : kind === "rifle" || kind === "energy"
          ? 1500 + Math.random() * 500
          : 900 + Math.random() * 550;
  const style = {
    left: kind === "nyan" ? (flipped ? "auto" : "-22rem") : `${6 + Math.random() * 82}%`,
    right: kind === "nyan" && flipped ? "-22rem" : "auto",
    top:
      kind === "glasses"
        ? "-5rem"
        : kind === "nyan"
          ? `${10 + Math.random() * 68}%`
          : `${12 + Math.random() * 64}%`,
    "--event-duration": `${duration}ms`,
    "--event-scale": `${0.72 + Math.random() * 0.62}`,
    "--event-rotation": `${-18 + Math.random() * 36}deg`,
    "--event-drop": `${65 + Math.random() * 35}vh`,
  } as CSSProperties;

  events.value.push({ id, kind, flipped, style });
  const timer = window.setTimeout(() => {
    events.value = events.value.filter((event) => event.id !== id);
    removalTimers.delete(timer);
  }, duration + 150);
  removalTimers.add(timer);
}

function burst(): void {
  (["airhorn", "scope", "glasses", "nyan", "headshot", randomKind()] as EventKind[])
    .forEach((kind, index) => {
      const timer = window.setTimeout(() => {
        spawn(kind);
        removalTimers.delete(timer);
      }, index * 90);
      removalTimers.add(timer);
    });
}

function scheduleNext(): void {
  spawnTimer = window.setTimeout(() => {
    spawn();
    scheduleNext();
  }, 900 + Math.random() * 1400);
}

watch(blazePulse, burst);

onMounted(() => {
  burst();
  scheduleNext();
});

onBeforeUnmount(() => {
  if (spawnTimer !== null) window.clearTimeout(spawnTimer);
  removalTimers.forEach(window.clearTimeout);
  removalTimers.clear();
});

const particles = Array.from({ length: 24 }, (_, id) => {
  const left = (id * 41 + 7) % 101;
  const duration = 7 + (id % 6) * 1.3;
  const delay = -(id * 0.83);
  const size = 1.2 + (id % 5) * 0.34;
  const drift = ((id * 29) % 180) - 90;
  return {
    id,
    glyph: GLYPHS[id % GLYPHS.length],
    style: {
      left: `${left}%`,
      fontSize: `${size}rem`,
      animationDuration: `${duration}s`,
      animationDelay: `${delay}s`,
      "--blaze-drift": `${drift}px`,
    },
  };
});
</script>

<style scoped>
.blaze-storm {
  position: fixed;
  inset: 0;
  z-index: 0;
  overflow: hidden;
  pointer-events: none;
  background:
    linear-gradient(rgba(0, 0, 0, 0.32), rgba(0, 0, 0, 0.72)),
    repeating-linear-gradient(135deg, #171717 0 36px, #202020 36px 72px);
}
.blaze-burst {
  position: absolute;
  width: 80vmax;
  height: 80vmax;
  left: 50%;
  top: 45%;
  opacity: 0.2;
  background: repeating-conic-gradient(#4cff00 0 7deg, transparent 7deg 15deg);
  transform: translate(-50%, -50%);
  animation: blaze-spin 38s linear infinite;
}
.blaze-watermark {
  position: absolute;
  left: 50%;
  top: 50%;
  color: rgba(76, 255, 0, 0.1);
  font: 900 clamp(12rem, 42vw, 38rem) / 0.8 Impact, sans-serif;
  transform: translate(-50%, -50%) rotate(-8deg);
  text-shadow: 8px 8px 0 rgba(255, 77, 0, 0.08);
}
.blaze-shades {
  position: absolute;
  right: 2vw;
  top: 12vh;
  font-size: clamp(5rem, 10vw, 9rem);
  filter: drop-shadow(6px 6px 0 #4cff00);
  transform: rotate(9deg);
}
.blaze-doge {
  position: absolute;
  left: clamp(0.75rem, 3vw, 3rem);
  top: clamp(5.5rem, 13vh, 8rem);
  width: clamp(8rem, 19vw, 15rem);
  aspect-ratio: 1;
  object-fit: cover;
  border: 4px solid #4cff00;
  border-radius: 10px;
  box-shadow: 7px 7px 0 #ff4d00, 12px 12px 0 #ffef00;
  opacity: 0.78;
  transform: rotate(-6deg);
  animation: doge-zoom 3.5s ease-in-out infinite;
}
.blaze-joint {
  position: absolute;
  right: clamp(4rem, 15vw, 13rem);
  bottom: clamp(5rem, 16vh, 10rem);
  width: clamp(8rem, 16vw, 12rem);
  height: clamp(1.5rem, 3vw, 2.25rem);
  background:
    repeating-linear-gradient(90deg, transparent 0 13px, rgba(90, 65, 30, 0.12) 14px 17px),
    linear-gradient(90deg, #b77d31 0 17%, #ead9ad 18% 86%, #7e3f1f 87% 93%, #ff5a00 94%);
  clip-path: polygon(0 36%, 87% 0, 96% 8%, 100% 28%, 100% 72%, 96% 92%, 87% 100%, 0 64%);
  filter: drop-shadow(0 0 7px #ff4d00) drop-shadow(6px 6px 0 rgba(0, 0, 0, 0.75));
  image-rendering: pixelated;
  transform: rotate(-17deg);
}
.blaze-joint span {
  position: absolute;
  left: 48%;
  top: 50%;
  color: #477a25;
  font: 900 clamp(0.65rem, 1.35vw, 1rem) / 1 monospace;
  letter-spacing: 0.25rem;
  transform: translate(-50%, -50%);
}
.blaze-joint span::before { content: "▪ ▪ ▪"; }
.blaze-joint::before {
  content: "";
  position: absolute;
  right: 1px;
  top: 30%;
  width: 0.6rem;
  height: 40%;
  background: #ffef00;
  box-shadow: 3px 0 0 #ff4d00, 6px 0 0 rgba(255, 77, 0, 0.35);
}
.blaze-joint::after {
  content: "▪  ▪  ▪";
  position: absolute;
  right: -4.2rem;
  top: -2.8rem;
  color: rgba(255, 255, 255, 0.65);
  font: 900 1.5rem / 1 monospace;
  text-shadow: -0.8rem -0.9rem 0 rgba(255, 255, 255, 0.38), -1.4rem -1.9rem 0 rgba(255, 255, 255, 0.2);
  transform: rotate(72deg);
}
.blaze-banner {
  position: absolute;
  padding: 0.2rem 1rem;
  color: #fff;
  background: #ff4d00;
  border: 4px solid #ffef00;
  font: 900 clamp(1rem, 3vw, 2.8rem) / 1 Impact, sans-serif;
  letter-spacing: 0.08em;
  text-shadow: 3px 3px 0 #000;
  box-shadow: 5px 5px 0 #000;
}
.blaze-banner--left {
  left: -1rem;
  bottom: 11vh;
  transform: rotate(8deg);
}
.blaze-banner--right {
  right: -0.5rem;
  bottom: 8vh;
  background: #4cff00;
  color: #ffef00;
  transform: rotate(-7deg);
}
.blaze-particle {
  position: absolute;
  bottom: -5rem;
  opacity: 0;
  font-family: Impact, sans-serif;
  font-weight: 900;
  color: #ffef00;
  text-shadow: 2px 2px 0 #000;
  animation: blaze-rise linear infinite;
}
.blaze-events {
  position: absolute;
  inset: 0;
  overflow: hidden;
}
.blaze-event {
  --event-duration: 1200ms;
  --event-scale: 1;
  --event-rotation: 0deg;
  --event-drop: 80vh;
  position: absolute;
  z-index: 2;
  width: clamp(9rem, 19vw, 17rem);
  transform-origin: center;
}
.blaze-event--airhorn {
  animation: airhorn-blast var(--event-duration) ease-out forwards;
}
.blaze-event__airhorn {
  display: block;
  width: 100%;
  filter: drop-shadow(5px 5px 0 #000) drop-shadow(0 0 8px #ffef00);
}
.blaze-event.is-flipped .blaze-event__airhorn {
  transform: scaleX(-1);
}
.blaze-event__sound-waves {
  position: absolute;
  left: 78%;
  top: 12%;
  color: #ffef00;
  font: 900 clamp(2rem, 5vw, 4.5rem) / 1 Impact, sans-serif;
  letter-spacing: -0.2em;
  text-shadow: 3px 3px 0 #ff4d00, 5px 5px 0 #000;
  animation: sound-wave-pulse 180ms ease-in-out infinite alternate;
}
.blaze-event.is-flipped .blaze-event__sound-waves {
  left: auto;
  right: 78%;
  transform: scaleX(-1);
}
.blaze-event--scope {
  width: clamp(7rem, 15vw, 12rem);
  aspect-ratio: 1;
  animation: scope-snap var(--event-duration) cubic-bezier(0.2, 0.8, 0.2, 1) forwards;
}
.blaze-event__scope {
  position: absolute;
  inset: 0;
  border: 7px solid #ff3131;
  border-radius: 50%;
  filter: drop-shadow(3px 3px 0 #000) drop-shadow(0 0 8px #fff);
}
.blaze-event__scope::before,
.blaze-event__scope::after {
  content: "";
  position: absolute;
  left: 50%;
  top: 50%;
  background: #fff;
  box-shadow: 2px 2px 0 #000;
  transform: translate(-50%, -50%);
}
.blaze-event__scope::before { width: 140%; height: 5px; }
.blaze-event__scope::after { width: 5px; height: 140%; }
.blaze-event__scope span {
  position: absolute;
  left: 50%;
  bottom: -2.4rem;
  color: #ffef00;
  font: 900 clamp(1.1rem, 2.4vw, 2rem) / 1 Impact, sans-serif;
  white-space: nowrap;
  text-shadow: 3px 3px 0 #000;
  transform: translateX(-50%);
}
.blaze-event--glasses {
  width: clamp(7rem, 15vw, 12rem);
  animation: glasses-drop var(--event-duration) cubic-bezier(0.3, 0, 0.65, 1) forwards;
}
.blaze-event__glasses {
  display: flex;
  align-items: flex-start;
  transform: rotate(var(--event-rotation));
  filter: drop-shadow(5px 5px 0 rgba(76, 255, 0, 0.8));
}
.blaze-event__glasses i {
  position: relative;
  display: block;
  width: 4.8rem;
  height: 2.5rem;
  background: repeating-linear-gradient(to bottom, #050505 0 6px, #333 7px 9px);
  border: 5px solid #050505;
  clip-path: polygon(0 0, 100% 0, 88% 100%, 14% 100%);
}
.blaze-event__glasses i::after {
  content: "";
  position: absolute;
  width: 0.55rem;
  height: 0.55rem;
  left: 0.7rem;
  top: 0.35rem;
  background: #fff;
  box-shadow: 0.55rem 0.55rem 0 #fff;
}
.blaze-event__glasses b {
  display: block;
  width: 1.2rem;
  height: 0.5rem;
  margin-top: 0.35rem;
  background: #050505;
}
.blaze-event--nyan {
  width: clamp(10rem, 20vw, 16rem);
  animation: nyan-fly-right var(--event-duration) linear forwards;
}
.blaze-event--nyan.is-flipped {
  animation-name: nyan-fly-left;
}
.blaze-event__nyan {
  position: relative;
  z-index: 1;
  animation: nyan-bob 360ms steps(2, end) infinite;
}
.blaze-event__nyan img {
  position: relative;
  z-index: 2;
  display: block;
  width: 100%;
  image-rendering: pixelated;
  filter: drop-shadow(4px 4px 0 #000);
}
.blaze-event--nyan.is-flipped .blaze-event__nyan img {
  transform: scaleX(-1);
}
.blaze-event__rainbow {
  position: absolute;
  right: 78%;
  top: 27%;
  z-index: 1;
  width: 24rem;
  height: 46%;
  background: linear-gradient(
    to bottom,
    #ff3131 0 16.66%,
    #ff9d00 16.66% 33.32%,
    #ffef00 33.32% 49.98%,
    #4cff00 49.98% 66.64%,
    #20b8ff 66.64% 83.3%,
    #a83dff 83.3%
  );
  box-shadow: 0 4px 0 rgba(0, 0, 0, 0.45);
  transform-origin: right center;
  animation: rainbow-wave 280ms steps(2, end) infinite;
}
.blaze-event--nyan.is-flipped .blaze-event__rainbow {
  left: 78%;
  right: auto;
  transform-origin: left center;
}
.blaze-event--rifle {
  width: clamp(18rem, 42vw, 38rem);
  animation: rifle-sweep var(--event-duration) cubic-bezier(0.2, 0.9, 0.25, 1) forwards;
}
.blaze-event__rifle {
  display: block;
  width: 100%;
  filter: drop-shadow(6px 6px 0 #000) drop-shadow(0 0 9px #4cff00);
}
.blaze-event--rifle.is-flipped .blaze-event__rifle { transform: scaleX(-1); }
.blaze-event--energy {
  width: clamp(4rem, 8vw, 7rem);
  animation: energy-pop var(--event-duration) cubic-bezier(0.15, 0.8, 0.3, 1) forwards;
}
.blaze-event__energy {
  display: block;
  width: 100%;
  filter: drop-shadow(5px 5px 0 #000) drop-shadow(0 0 12px #4cff00);
}
.blaze-event--headshot,
.blaze-event--sixtynine {
  width: auto;
  animation: meme-text-slam var(--event-duration) cubic-bezier(0.15, 0.85, 0.2, 1) forwards;
}
.blaze-event__meme-text {
  color: #ffef00;
  font: 900 clamp(2rem, 7vw, 6rem) / 0.9 Impact, Haettenschweiler, sans-serif;
  letter-spacing: 0.04em;
  white-space: nowrap;
  -webkit-text-stroke: clamp(1px, 0.3vw, 4px) #000;
  paint-order: stroke fill;
  text-shadow: 6px 6px 0 #ff4d00, 10px 10px 0 #4cff00;
}
.blaze-event--sixtynine .blaze-event__meme-text {
  color: #4cff00;
  font-size: clamp(5rem, 15vw, 13rem);
  text-shadow: 7px 7px 0 #ff4d00, 12px 12px 0 #ffef00;
}
@keyframes airhorn-blast {
  0% { opacity: 0; transform: translate(-50%, -50%) scale(0.2) rotate(var(--event-rotation)); }
  18% { opacity: 1; transform: translate(-50%, -50%) scale(calc(var(--event-scale) * 1.15)) rotate(calc(var(--event-rotation) + 4deg)); }
  35% { transform: translate(-50%, -50%) scale(var(--event-scale)) rotate(calc(var(--event-rotation) - 4deg)); }
  52% { transform: translate(-50%, -50%) scale(calc(var(--event-scale) * 1.08)) rotate(calc(var(--event-rotation) + 3deg)); }
  100% { opacity: 0; transform: translate(-50%, -50%) scale(calc(var(--event-scale) * 1.25)) rotate(var(--event-rotation)); }
}
@keyframes sound-wave-pulse {
  to { opacity: 0.45; scale: 1.25; }
}
@keyframes scope-snap {
  0% { opacity: 0; transform: translate(-50%, -50%) scale(4) rotate(-25deg); }
  28% { opacity: 1; transform: translate(-50%, -50%) scale(var(--event-scale)) rotate(0); }
  72% { opacity: 1; }
  100% { opacity: 0; transform: translate(-50%, -50%) scale(calc(var(--event-scale) * 0.8)) rotate(8deg); }
}
@keyframes glasses-drop {
  0% { opacity: 0; transform: translate(-50%, -6rem) scale(var(--event-scale)); }
  12% { opacity: 1; }
  78% { opacity: 1; }
  100% { opacity: 0; transform: translate(-50%, var(--event-drop)) scale(var(--event-scale)); }
}
@keyframes nyan-fly-right {
  0% { opacity: 0; transform: translateX(0) scale(var(--event-scale)); }
  6%, 92% { opacity: 1; }
  100% { opacity: 0; transform: translateX(calc(100vw + 42rem)) scale(var(--event-scale)); }
}
@keyframes nyan-fly-left {
  0% { opacity: 0; transform: translateX(0) scale(var(--event-scale)); }
  6%, 92% { opacity: 1; }
  100% { opacity: 0; transform: translateX(calc(-100vw - 42rem)) scale(var(--event-scale)); }
}
@keyframes nyan-bob {
  50% { transform: translateY(-0.8rem); }
}
@keyframes rainbow-wave {
  50% { transform: translateY(0.55rem) scaleY(0.82); filter: hue-rotate(18deg); }
}
@keyframes rifle-sweep {
  0% { opacity: 0; transform: translate(-50%, -50%) scale(0.35) rotate(-20deg); }
  28% { opacity: 1; transform: translate(-50%, -50%) scale(var(--event-scale)) rotate(4deg); }
  70% { opacity: 1; transform: translate(-50%, -50%) scale(calc(var(--event-scale) * 1.04)) rotate(-2deg); }
  100% { opacity: 0; transform: translate(-35%, -60%) scale(calc(var(--event-scale) * 1.25)) rotate(8deg); }
}
@keyframes energy-pop {
  0% { opacity: 0; transform: translate(-50%, -50%) scale(0.2) rotate(-35deg); }
  22% { opacity: 1; transform: translate(-50%, -50%) scale(calc(var(--event-scale) * 1.2)) rotate(8deg); }
  68% { opacity: 1; transform: translate(-50%, -50%) scale(var(--event-scale)) rotate(-5deg); }
  100% { opacity: 0; transform: translate(-50%, -70%) scale(calc(var(--event-scale) * 1.15)) rotate(16deg); }
}
@keyframes meme-text-slam {
  0% { opacity: 0; transform: translate(-50%, -50%) scale(5) rotate(-14deg); }
  24% { opacity: 1; transform: translate(-50%, -50%) scale(var(--event-scale)) rotate(2deg); }
  70% { opacity: 1; transform: translate(-50%, -50%) scale(calc(var(--event-scale) * 1.06)) rotate(-1deg); }
  100% { opacity: 0; transform: translate(-50%, -50%) scale(calc(var(--event-scale) * 1.55)) rotate(5deg); }
}
@keyframes blaze-rise {
  0% { opacity: 0; transform: translate3d(0, 0, 0) rotate(-12deg); }
  12% { opacity: 0.8; }
  85% { opacity: 0.65; }
  100% { opacity: 0; transform: translate3d(var(--blaze-drift), -115vh, 0) rotate(18deg); }
}
@keyframes blaze-spin {
  to { transform: translate(-50%, -50%) rotate(360deg); }
}
@keyframes doge-zoom {
  0%, 100% { transform: rotate(-6deg) scale(1); }
  50% { transform: rotate(-3deg) scale(1.04); }
}
@media (prefers-reduced-motion: reduce) {
  .blaze-burst,
  .blaze-particle,
  .blaze-doge { animation: none; }
  .blaze-particle { display: none; }
  .blaze-events { display: none; }
}
</style>
