"use client";

// The BSU withdrawal's confirm sheet (rule 9, FR-22; DESIGN «Sheet»; EXPERIENCE «BSU
// withdrawal»; Story 3.2): what comes to the current account, the deductions taken back,
// and the engine's sentence that the BSU closes for the rest of the game. The safe choice
// comes first, as in «Crisis check»: «Avbryt», then «Ta ut hele BSU-en». While the
// withdrawal saves the sheet can't be closed and the button reads «Lagrer …» (then «Prøver
// fortsatt …» with «Prøv igjen»); offline it is locked, described by the offline bar. Offline
// while it saves, ×, Esc and the scrim close the sheet again (review of #349, D1): the
// withdrawal keeps trying behind it, and once it is still trying the transfer section shows
// the «Prøv igjen» (#504). «Avbryt» stays locked, since it would not cancel the withdrawal.
// The dialog is described by the figures and the sentence (#325), so a screen reader hears
// what comes in, what goes back and that the BSU closes. Every figure and the sentence come
// from the view (AD-13); the labels are UI chrome.
import type { PlayerView } from "@/shared/api/client";
import { SAVING_MESSAGE, STILL_TRYING_MESSAGE } from "@/shared/api/messages";
import { Button } from "@/shared/ui/Button/Button";
import { ChromeLine } from "@/shared/ui/ChromeLine/ChromeLine";
import { OFFLINE_BAR_ID } from "@/shared/ui/OfflineBar/OfflineBar";
import { Sheet } from "@/shared/ui/Sheet/Sheet";
import styles from "./Bank.module.css";

export const WITHDRAW_TITLE = "Ta ut hele BSU-en?";
export const WITHDRAW_LABEL = "Ta ut hele BSU-en";
export const CANCEL_LABEL = "Avbryt";
export const PAYOUT_LABEL = "Til brukskontoen";
export const CLAWBACK_LABEL = "Skattefradrag du betaler tilbake";
/** The confirm button's id: while it saves, it says why the bank's controls are locked. */
export const WITHDRAW_BUTTON_ID = "bank-withdraw-confirm";
const FIGURES_ID = "bank-withdraw-figures";
const SENTENCE_ID = "bank-withdraw-sentence";

type Withdraw = NonNullable<NonNullable<PlayerView["bank"]>["bsu_withdraw"]>;

type BsuWithdrawSheetProps = {
  open: boolean;
  onClose: () => void;
  withdraw: Withdraw;
  /** This withdrawal is out. */
  saving: boolean;
  stillTrying: boolean;
  offline: boolean;
  onConfirm: () => void;
  onRetry: () => void;
};

export function BsuWithdrawSheet({
  open,
  onClose,
  withdraw,
  saving,
  stillTrying,
  offline,
  onConfirm,
  onRetry,
}: BsuWithdrawSheetProps) {
  return (
    <Sheet
      open={open}
      onClose={onClose}
      title={WITHDRAW_TITLE}
      describedBy={`${FIGURES_ID} ${SENTENCE_ID}`}
      lockedBy={saving && !offline ? WITHDRAW_BUTTON_ID : undefined}
    >
      <dl id={FIGURES_ID} className={styles.withdrawFigures}>
        <div className={styles.withdrawLine}>
          <dt>{PAYOUT_LABEL}</dt>
          <dd>{withdraw.payout_text}</dd>
        </div>
        <div className={styles.withdrawLine}>
          <dt>{CLAWBACK_LABEL}</dt>
          <dd>{withdraw.clawback_text}</dd>
        </div>
      </dl>
      <p id={SENTENCE_ID} className={styles.withdrawSentence}>
        {withdraw.sentence}
      </p>
      <div className={styles.withdrawButtons}>
        <Button
          variant="secondary"
          block
          locked={saving}
          aria-describedby={saving ? WITHDRAW_BUTTON_ID : undefined}
          onClick={() => {
            if (!saving) onClose();
          }}
        >
          {CANCEL_LABEL}
        </Button>
        <Button
          id={WITHDRAW_BUTTON_ID}
          variant="primary"
          block
          saving={saving}
          locked={offline}
          aria-describedby={offline ? OFFLINE_BAR_ID : undefined}
          onClick={() => {
            if (!saving && !offline) onConfirm();
          }}
        >
          {saving ? (stillTrying ? STILL_TRYING_MESSAGE : SAVING_MESSAGE) : WITHDRAW_LABEL}
        </Button>
      </div>
      {stillTrying && <ChromeLine className={styles.chromeGap} onRetry={onRetry} />}
    </Sheet>
  );
}
