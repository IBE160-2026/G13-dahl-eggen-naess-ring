"use client";

// The amount field (EXPERIENCE «Amount entry», UX-DR44; Story 3.1): one field labelled with
// what it does, `inputmode="numeric"`, «kr» after it, tabular figures, and the engine's
// range under it as a hint linked to the field. It looks like the account forms' fields.
// The client checks only that something is typed and that it is a whole number
// (`parseAmount`); every limit is the server's (AD-13). An error, the client's or a
// refusal's, gets the red border, `aria-invalid` and is linked after the hint; the caller
// moves focus to the field. While the amount saves the field is read-only, so what was
// sent is what it shows.
import { useId, type Ref } from "react";
import {
  AMOUNT_MISSING_MESSAGE,
  AMOUNT_NOT_WHOLE_MESSAGE,
  AMOUNT_TOO_LARGE_MESSAGE,
} from "@/shared/api/messages";
import styles from "./AmountField.module.css";

/** The unit after the field. */
export const AMOUNT_UNIT = "kr";

export type ParsedAmount = { ok: true; amount: number } | { ok: false; message: string };

/** The client's check: spaces and no-break spaces are dropped («1 000»), then only digits
 *  count. Leading zeros are fine. A number above `Number.MAX_SAFE_INTEGER` can't be sent
 *  exactly, so it is refused too. Anything else names its message and nothing is sent. */
export function parseAmount(raw: string): ParsedAmount {
  const digits = raw.replace(/[\s ]/g, "");
  if (digits === "") return { ok: false, message: AMOUNT_MISSING_MESSAGE };
  if (!/^\d+$/.test(digits)) return { ok: false, message: AMOUNT_NOT_WHOLE_MESSAGE };
  const amount = Number(digits);
  // Every digit string above the limit reads as 2^53 or more, which isn't safe.
  if (!Number.isSafeInteger(amount)) return { ok: false, message: AMOUNT_TOO_LARGE_MESSAGE };
  return { ok: true, amount };
}

type AmountFieldProps = {
  label: string;
  value: string;
  onChange: (value: string) => void;
  /** The engine's range, e.g. «Fra 1 kr til 12 300 kr». */
  hint: string;
  /** The message to show at the field, or null. */
  error: string | null;
  inputRef?: Ref<HTMLInputElement>;
  /** While the amount saves: the field keeps focus and its text, and takes no input. */
  readOnly?: boolean;
};

export function AmountField({
  label,
  value,
  onChange,
  hint,
  error,
  inputRef,
  readOnly = false,
}: AmountFieldProps) {
  const id = useId();
  const hintId = `${id}-hint`;
  const errorId = `${id}-error`;
  const invalid = error !== null;
  return (
    <div className={styles.field}>
      <label htmlFor={id} className={styles.label}>
        {label}
      </label>
      <div className={invalid ? `${styles.box} ${styles.invalid}` : styles.box}>
        <input
          ref={inputRef}
          id={id}
          type="text"
          inputMode="numeric"
          autoComplete="off"
          enterKeyHint="done"
          value={value}
          readOnly={readOnly}
          onChange={(event) => onChange(event.target.value)}
          aria-invalid={invalid ? "true" : undefined}
          aria-describedby={invalid ? `${hintId} ${errorId}` : hintId}
          className={styles.input}
        />
        <span className={styles.unit} aria-hidden="true">
          {AMOUNT_UNIT}
        </span>
      </div>
      <p id={hintId} className={styles.hint}>
        {hint}
      </p>
      {invalid && (
        <p id={errorId} className={styles.error}>
          {error}
        </p>
      )}
    </div>
  );
}
