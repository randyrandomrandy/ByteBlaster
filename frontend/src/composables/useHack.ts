import confetti from "canvas-confetti";
import { ref } from "vue";
import { celebrate } from "@/composables/useConfetti";
import { useMoneyBalance } from "@/composables/useMoneyBalance";
import { useSkinSfx } from "@/composables/useSkinSfx";
import { useBadgesStore } from "@/stores/badges";
import { useThemeStore } from "@/stores/theme";

// Overlay pulses — bumped to (re-)fire the cyber ACCESS GRANTED and government
// CLASSIFIED overlays, which `watch` these module-level refs.
export const cyberPulse = ref(0);
export const govPulse = ref(0);
export const blazePulse = ref(0);

// The secret `h` = hack shortcut. Fires a skin-specific effect and reports the
// (one-shot) Hacker badge. All effects are cosmetic and client-local.
export function triggerHack(): void {
  const theme = useThemeStore();
  const badges = useBadgesStore();
  const sfx = useSkinSfx();

  switch (theme.skin) {
    case "money": {
      const bank = useMoneyBalance();
      bank.addBalance(1_000_000 + Math.floor(Math.random() * 4_000_000));
      sfx.cashRegister();
      celebrate({
        colors: ["#ffd700", "#d4af00", "#ffe680", "#b8902b"],
        shapes: [confetti.shapeFromText({ text: "💰", scalar: 2 })],
        scalar: 2,
        particleCount: 60,
      });
      break;
    }
    case "pink":
      celebrate({
        colors: ["#ff6ec7", "#ff9ecb", "#ffd1e8"],
        shapes: [confetti.shapeFromText({ text: "❤️", scalar: 2 })],
        scalar: 1.6,
      });
      break;
    case "cyber":
      cyberPulse.value += 1;
      sfx.glitch();
      celebrate({ colors: ["#00ff66", "#7dffb0", "#0c5a2c"], origin: { y: 0.6 } });
      break;
    case "government":
      govPulse.value += 1;
      sfx.stamp();
      break;
    case "blazecore":
      blazePulse.value += 1;
      celebrate({
        colors: ["#4cff00", "#ffef00", "#ff4d00", "#ffffff"],
        shapes: [
          confetti.shapeFromText({ text: "😎", scalar: 2 }),
          confetti.shapeFromText({ text: "🔥", scalar: 2 }),
          confetti.shapeFromText({ text: "🌿", scalar: 2 }),
        ],
        scalar: 1.8,
        particleCount: 80,
        spread: 110,
      });
      break;
    default:
      celebrate();
  }

  void badges.reportHack();
}
