import confetti from "canvas-confetti";
import type { Options } from "canvas-confetti";

// Default celebratory burst. Pass overrides for themed variants
// (e.g. custom colors/shapes) — merged over these defaults.
export function celebrate(opts: Options = {}): void {
  void confetti({
    particleCount: 80,
    spread: 70,
    origin: { y: 0.7 },
    zIndex: 30,
    disableForReducedMotion: true,
    ...opts,
  });
}
