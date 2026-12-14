"use client";

// The moped the player owns, in the bank (FR-29, rule 14; DESIGN «Option row», «Sheet»;
// EXPERIENCE «Open options»; Story 8.3). The row has the option row's shape: «Mopeden din»
// with its value now at the right («Verdi nå»), the bought line and the insurance line under
// it, then «Selg», which opens the sell sheet (it asks once). «Selg» is locked like the
// bank's other controls: offline, while an action saves, and when the view says `locked`
// (a finished life or the setup). Story 8.4: a gift moped in the month it was taken has
// «Selg» locked with the engine's reason (`sell_reason`), since it can be sold from the next
// month. #550: in the setup or on a finished life `sell_reason` says that instead
// («Spillet er avsluttet, så du kan ikke selge mopeden.»), so the lock is never silent.
//
// The sheet shows what the player gets now, what changes (insurance and fuel stop from next
// month, the bus comes back, the moped leaves the room), then «Avbryt» first and «Selg
// mopeden» second, safe first as in the BSU withdrawal. While the sale saves the sheet
// can't be closed and the button reads «Lagrer …» (then «Prøver fortsatt …» with «Prøv
// igjen»); offline the button is locked, described by the offline bar, and ×, Esc and the
// scrim close it again, since the sale keeps trying behind it. Every text and figure comes
// from the view's `belongings` part (AD-13); only the cancel label is chrome.
import type { PlayerView } from "@/shared/api/client";
import { SAVING_MESSAGE, STILL_TRYING_MESSAGE } from "@/shared/api/messages";
import { Button } from "@/shared/ui/Button/Button";
import { ChromeLine } from "@/shared/ui/ChromeLine/ChromeLine";
import { LockedButton } from "@/shared/ui/LockedButton/LockedButton";
import { OFFLINE_BAR_ID } from "@/shared/ui/OfflineBar/OfflineBar";
import { Sheet } from "@/shared/ui/Sheet/Sheet";
import styles from "./OwnedMoped.module.css";

export type OwnedMoped = NonNullable<NonNullable<PlayerView["belongings"]>["moped"]>;

export const CANCEL_LABEL = "Avbryt";
/** The sheet's confirm button's id: while it saves, it says why the controls are locked. */
export const SELL_BUTTON_ID = "moped-sell-confirm";
const SHEET_VALUE_ID = "moped-sell-value";
const SHEET_CHANGES_ID = "moped-sell-changes";

type OwnedMopedRowProps = {
  moped: OwnedMoped;
  saving: boolean;
  offline: boolean;
  /** What says why «Selg» is locked while an action saves. */
  savingId?: string;
  onSell: () => void;
};

export function OwnedMopedRow({ moped, saving, offline, savingId, onSell }: OwnedMopedRowProps) {
  const locked = offline || saving || moped.locked;
  return (
    <li className={styles.row} data-option="moped" data-model={moped.model}>
      <div className={styles.line}>
        <span className={styles.name}>{moped.name}</span>
        <span className={styles.value}>
          <span className={styles.valueLabel}>{moped.value_label}</span>
          <span className={styles.amount}>{moped.value_text}</span>
        </span>
      </div>
      <ul className={styles.sub}>
        {moped.sub.map((line) => (
          <li key={line}>{line}</li>
        ))}
      </ul>
      <div className={styles.action}>
        {moped.sell_reason ? (
          // The setup or a finished life (#550), or a gift moped in the month it was taken
          // (Story 8.4, review of #405): «Selg» is locked with the engine's reason as its
          // meta line (UX-DR11, UX-DR31).
          <LockedButton variant="secondary" reason={moped.sell_reason}>
            {moped.action_label} <span className={styles.hidden}>{moped.name}</span>
          </LockedButton>
        ) : (
          <Button
            variant="secondary"
            locked={locked}
            aria-haspopup="dialog"
            aria-describedby={offline ? OFFLINE_BAR_ID : saving ? savingId : undefined}
            onClick={() => {
              if (!locked) onSell();
            }}
          >
            {moped.action_label} <span className={styles.hidden}>{moped.name}</span>
          </Button>
        )}
      </div>
    </li>
  );
}

type MopedSellSheetProps = {
  open: boolean;
  onClose: () => void;
  moped: OwnedMoped;
  /** This sale is out. */
  saving: boolean;
  stillTrying: boolean;
  offline: boolean;
  onConfirm: () => void;
  onRetry: () => void;
};

export function MopedSellSheet({
  open,
  onClose,
  moped,
  saving,
  stillTrying,
  offline,
  onConfirm,
  onRetry,
}: MopedSellSheetProps) {
  return (
    <Sheet
      open={open}
      onClose={onClose}
      title={moped.sheet_heading}
      describedBy={`${SHEET_VALUE_ID} ${SHEET_CHANGES_ID}`}
      lockedBy={saving && !offline ? SELL_BUTTON_ID : undefined}
    >
      <p id={SHEET_VALUE_ID} className={styles.sheetValue}>
        {moped.sheet_value}
      </p>
      <p id={SHEET_CHANGES_ID} className={styles.sheetChanges}>
        {moped.sheet_changes}
      </p>
      <div className={styles.sheetButtons}>
        <Button
          variant="secondary"
          block
          locked={saving}
          aria-describedby={saving ? SELL_BUTTON_ID : undefined}
          onClick={() => {
            if (!saving) onClose();
          }}
        >
          {CANCEL_LABEL}
        </Button>
        <Button
          id={SELL_BUTTON_ID}
          variant="primary"
          block
          saving={saving}
          locked={offline}
          aria-describedby={offline ? OFFLINE_BAR_ID : undefined}
          onClick={() => {
            if (!saving && !offline) onConfirm();
          }}
        >
          {saving ? (stillTrying ? STILL_TRYING_MESSAGE : SAVING_MESSAGE) : moped.sheet_confirm}
        </Button>
      </div>
      {stillTrying && <ChromeLine className={styles.chromeGap} onRetry={onRetry} />}
    </Sheet>
  );
}
