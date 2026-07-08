import { ref } from "vue";

// Shared cosmetic "bank balance" for the money skin. Both the boot overlay
// (BANK BALANCE: $X) and the running HUD ticker read this one value so they
// never disagree. Pure theatre — not persisted or sent anywhere.
function roll(): number {
  return 10_000_000 + Math.floor(Math.random() * 89_999_999);
}

const balance = ref(roll());

// Re-roll the starting fortune. Called by the boot overlay when the user
// switches into the money skin so each activation gets a fresh number.
function rollBalance(): number {
  balance.value = roll();
  return balance.value;
}

// Inject a windfall (e.g. the `h` hack shortcut).
function addBalance(n: number): void {
  balance.value += n;
}

export function useMoneyBalance() {
  return { balance, rollBalance, addBalance };
}
