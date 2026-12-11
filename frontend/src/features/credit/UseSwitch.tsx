// «Bruk kortet» (FR-26, UX-DR24; DESIGN «Switch», «Card panel»; Story 7.2): the switch that
// says where purchases go. One button with `role="switch"` and `aria-checked`: the label and
// the engine's sub line (purchases on the card when they fit, or from the accounts) at the
// left, the 48 × 28px track at the right, and the whole row is the target. A press sends
// `set_card_use` with the other state; it applies at once, and focus stays on the switch
// (EXPERIENCE «Focus»). The engine's note when the card has no room left follows it and
// describes it too. Saving
// reads «Lagrer …» in the sub line; locked offline (described by the offline bar), while
// another money action saves, or with the engine's turn lock as its reason.
import { SAVING_MESSAGE } from "@/shared/api/messages";
import styles from "./Credit.module.css";

export type CardUse = {
  label: string;
  on: boolean;
  sub: string;
  full_note: string | null;
  locked_reason: string | null;
};

type UseSwitchProps = {
  use: CardUse;
  saving: boolean;
  locked: boolean;
  describedBy?: string;
  onToggle: (on: boolean) => void;
};

export function UseSwitch({ use, saving, locked, describedBy, onToggle }: UseSwitchProps) {
  const off = locked || use.locked_reason !== null;
  const reasonId = use.locked_reason ? "card-use-reason" : undefined;
  const fullId = use.full_note ? "card-use-full" : undefined;
  return (
    <div className={styles.use}>
      <button
        type="button"
        role="switch"
        aria-checked={use.on}
        aria-disabled={off || saving ? true : undefined}
        aria-describedby={[describedBy, "card-use-sub", fullId, reasonId].filter(Boolean).join(" ")}
        className={styles.switchRow}
        onClick={() => {
          if (off || saving) return;
          onToggle(!use.on);
        }}
      >
        <span className={styles.switchText}>
          <span className={styles.switchLabel}>{use.label}</span>
          <span id="card-use-sub" className={styles.meta}>
            {saving ? SAVING_MESSAGE : use.sub}
          </span>
        </span>
        <span className={styles.track} data-on={use.on} aria-hidden="true">
          <span className={styles.knob} />
        </span>
      </button>
      {use.locked_reason && (
        <p id="card-use-reason" className={styles.meta}>
          {use.locked_reason}
        </p>
      )}
      {use.full_note && (
        <p id="card-use-full" className={styles.note}>
          {use.full_note}
        </p>
      )}
    </div>
  );
}
