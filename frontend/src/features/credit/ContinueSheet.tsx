"use client";

// The confirm sheet before continuing (FR-49, UX-DR26; EXPERIENCE «Crisis check», «Confirm
// before continuing»; mockup `fortsett`; Story 7.5). Hjem's CTA opens it while the view's
// `continue_warning` isn't `none`: the title is the engine's `continue_warning_text` («Krise
// i desember hvis du fortsetter nå», month 59's and month 60's own texts) and the body the
// band's sentence (what would start it). The safe choice comes first: «Til banken» closes it
// and goes to /penger to fix it, then «Fortsett likevel» sends the continue. ×, Esc and the
// scrim close it. While the continue saves the sheet can't be closed, «Til banken» is
// locked and «Fortsett likevel» reads «Lagrer …»; offline «Fortsett likevel» is locked,
// described by the offline bar. Every text but the two labels comes from the view (AD-13).
import { SAVING_MESSAGE, STILL_TRYING_MESSAGE } from "@/shared/api/messages";
import { Button } from "@/shared/ui/Button/Button";
import { OFFLINE_BAR_ID } from "@/shared/ui/OfflineBar/OfflineBar";
import { Sheet } from "@/shared/ui/Sheet/Sheet";
import styles from "./CrisisBand.module.css";

export const TO_BANK_LABEL = "Til banken";
export const CONTINUE_ANYWAY_LABEL = "Fortsett likevel";
/** «Fortsett likevel»'s id: while it saves, it says why the sheet can't be closed. */
export const CONTINUE_ANYWAY_ID = "continue-anyway";
const SENTENCE_ID = "continue-sheet-sentence";

type ContinueSheetProps = {
  open: boolean;
  onClose: () => void;
  /** The engine's `continue_warning_text`. */
  title: string;
  /** The band's sentence; null with no check. */
  sentence: string | null;
  /** The continue is out. */
  saving: boolean;
  stillTrying: boolean;
  offline: boolean;
  onContinue: () => void;
  onToBank: () => void;
};

export function ContinueSheet({
  open,
  onClose,
  title,
  sentence,
  saving,
  stillTrying,
  offline,
  onContinue,
  onToBank,
}: ContinueSheetProps) {
  return (
    <Sheet
      open={open}
      onClose={onClose}
      title={title}
      describedBy={sentence ? SENTENCE_ID : undefined}
      lockedBy={saving && !offline ? CONTINUE_ANYWAY_ID : undefined}
    >
      {sentence && (
        <p id={SENTENCE_ID} className={styles.sheetText}>
          {sentence}
        </p>
      )}
      <div className={styles.sheetButtons}>
        <Button
          variant="primary"
          block
          locked={saving}
          aria-describedby={saving ? CONTINUE_ANYWAY_ID : undefined}
          onClick={() => {
            if (!saving) onToBank();
          }}
        >
          {TO_BANK_LABEL}
        </Button>
        <Button
          id={CONTINUE_ANYWAY_ID}
          variant="secondary"
          block
          saving={saving}
          locked={offline}
          aria-describedby={offline ? OFFLINE_BAR_ID : undefined}
          onClick={() => {
            if (!saving && !offline) onContinue();
          }}
        >
          {saving ? (stillTrying ? STILL_TRYING_MESSAGE : SAVING_MESSAGE) : CONTINUE_ANYWAY_LABEL}
        </Button>
      </div>
    </Sheet>
  );
}
