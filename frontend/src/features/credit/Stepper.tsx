"use client";

// The stepper (DESIGN «Stepper», EXPERIENCE «Amount entry», UX-DR44; Story 7.1): the shared
// amount field with two 44px round buttons, − and +, around it, for an amount with a step
// above 1 kr (the card's fixed amount in 100 kr steps). A button moves the typed amount one
// step, snapped to the step and kept within the engine's `min` and `max`; at a limit it
// takes the locked look (`aria-disabled`) and does nothing. The player can still type: the
// client checks only that a whole number is typed (`parseAmount`), every limit is the
// server's (AD-13). Focus stays on the button pressed (EXPERIENCE «Stay on the control»).
import type { Ref } from "react";
import { AmountField, parseAmount } from "@/shared/ui/AmountField/AmountField";
import styles from "./Credit.module.css";

export const LESS_LABEL = "Mindre";
export const MORE_LABEL = "Mer";

export type StepRange = { min: number; max: number; step: number; range_hint: string };

/** One step from `raw` in `direction`, snapped to the step and kept within the range. An
 *  amount that can't be read starts from `min`. */
export function stepped(raw: string, range: StepRange, direction: 1 | -1): number {
  const parsed = parseAmount(raw);
  const { min, max, step } = range;
  if (!parsed.ok) return min;
  const now = parsed.amount;
  const next =
    direction === 1 ? Math.floor(now / step) * step + step : Math.ceil(now / step) * step - step;
  return Math.min(Math.max(next, min), max);
}

type StepperProps = {
  label: string;
  value: string;
  onChange: (value: string) => void;
  range: StepRange;
  error: string | null;
  inputRef?: Ref<HTMLInputElement>;
  readOnly?: boolean;
};

export function Stepper({
  label,
  value,
  onChange,
  range,
  error,
  inputRef,
  readOnly,
}: StepperProps) {
  const parsed = parseAmount(value);
  const atMin = parsed.ok && parsed.amount <= range.min;
  const atMax = parsed.ok && parsed.amount >= range.max;

  function step(direction: 1 | -1) {
    if (readOnly || (direction === 1 ? atMax : atMin)) return;
    onChange(String(stepped(value, range, direction)));
  }

  return (
    <div className={styles.stepper}>
      <button
        type="button"
        className={styles.stepButton}
        aria-label={LESS_LABEL}
        aria-disabled={atMin || readOnly ? "true" : undefined}
        onClick={() => step(-1)}
      >
        <span aria-hidden="true">−</span>
      </button>
      <div className={styles.stepperField}>
        <AmountField
          label={label}
          value={value}
          onChange={onChange}
          hint={range.range_hint}
          error={error}
          inputRef={inputRef}
          readOnly={readOnly}
        />
      </div>
      <button
        type="button"
        className={styles.stepButton}
        aria-label={MORE_LABEL}
        aria-disabled={atMax || readOnly ? "true" : undefined}
        onClick={() => step(1)}
      >
        <span aria-hidden="true">+</span>
      </button>
    </div>
  );
}
