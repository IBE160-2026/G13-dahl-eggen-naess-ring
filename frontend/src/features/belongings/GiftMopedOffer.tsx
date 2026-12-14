"use client";

// The gift moped's card in its offer's thread (FR-29, FR-55; DESIGN «Option row»;
// EXPERIENCE «Open options»; Story 8.4). M-081 from Mamma is a drawn offer, so the phone
// has no open option for it: the route finds this card by the row's `drawn_offer`
// (`gift_moped`) and fills it from the view's `belongings.gift`. It has the option card's
// shape: the name with the value at its right («Verdi 11 645 kr»), the description, the tip
// in italics, then «Ta imot» as the primary button, locked offline (described by the offline
// bar), while an action saves, and when the view says `locked`. In the setup or on a
// finished life the view's `locked_reason` («Du kan ta imot mopeden når oppstarten er
// ferdig.», «Spillet er avsluttet, så du kan ikke ta imot mopeden.») is read with the locked
// button (#550, UX-DR11). Taken, after its month or with a moped owned, the button gives
// way to the engine's line («Du tok imot mopeden.», «Tilbudet varte ut mai.», «Du har
// allerede en moped.»).
// A tap sends `take_gift_moped`; on success «Du tok imot mopeden.» is announced and focus
// moves to the status line once it renders. Every text is the engine's; only the
// announcement is chrome. A refusal is the chrome line.
import { useRouter } from "next/navigation";
import { useRef } from "react";
import type { PlayerView } from "@/shared/api/client";
import { sendAction, type PendingAction } from "@/shared/api/game";
import { GIFT_MOPED_TAKEN_MESSAGE, LOGGED_OUT_HREF, SAVING_MESSAGE } from "@/shared/api/messages";
import { Button } from "@/shared/ui/Button/Button";
import { announce } from "@/shared/ui/LiveRegion/announce";
import { LockedButton } from "@/shared/ui/LockedButton/LockedButton";
import { OFFLINE_BAR_ID } from "@/shared/ui/OfflineBar/OfflineBar";
import styles from "./GiftMopedOffer.module.css";

export type GiftMoped = NonNullable<NonNullable<PlayerView["belongings"]>["gift"]>;

const TAKE_GIFT = "take_gift_moped";

type GiftMopedOfferProps = {
  view: PlayerView;
  gift: GiftMoped;
  pendingAction: PendingAction | null;
  offline: boolean;
};

export function GiftMopedOffer({ view, gift, pendingAction, offline }: GiftMopedOfferProps) {
  const router = useRouter();
  const statusLine = useRef<HTMLParagraphElement>(null);
  const saving = pendingAction !== null;
  const takingThis = pendingAction?.action.type === TAKE_GIFT;
  const available = gift.status === "available";
  const label = (
    <>
      {gift.action_label} <span className={styles.hidden}>{gift.name}</span>
    </>
  );

  async function take() {
    if (saving || offline || gift.locked || gift.locked_reason) return;
    const outcome = await sendAction({ type: TAKE_GIFT }, view);
    if (outcome === "logged-out") {
      router.replace(LOGGED_OUT_HREF);
      return;
    }
    if (outcome !== "sent") return;
    announce(GIFT_MOPED_TAKEN_MESSAGE);
    // After the render with the new view, the button is gone and the line is there.
    requestAnimationFrame(() => statusLine.current?.focus());
  }

  return (
    <div className={styles.card} data-option="gift_moped">
      <div className={styles.line}>
        <span className={styles.name}>{gift.name}</span>
        <span className={styles.value}>{gift.value_text}</span>
      </div>
      <p className={styles.description}>{gift.description}</p>
      {gift.tip && <p className={styles.tip}>{gift.tip}</p>}
      {available ? (
        <div className={styles.action}>
          {gift.locked_reason ? (
            <LockedButton variant="primary" reason={gift.locked_reason}>
              {label}
            </LockedButton>
          ) : (
            <Button
              variant="primary"
              saving={takingThis}
              locked={offline || gift.locked || (saving && !takingThis)}
              aria-describedby={offline ? OFFLINE_BAR_ID : undefined}
              onClick={() => void take()}
            >
              {takingThis ? SAVING_MESSAGE : label}
            </Button>
          )}
        </div>
      ) : (
        gift.status_text && (
          <p ref={statusLine} tabIndex={-1} className={styles.status} data-status={gift.status}>
            {gift.status_text}
          </p>
        )
      )}
    </div>
  );
}
