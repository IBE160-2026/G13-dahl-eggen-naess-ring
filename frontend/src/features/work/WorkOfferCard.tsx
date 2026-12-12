"use client";

// An offer from the employer (FR-47, FR-55, FR-56; EXPERIENCE «Offer card»; Story 6.6), on
// /jobb under «Fra sjefen» and in its message's thread on /mobil: the answer to an hours
// request or the extra shifts. Every text comes from the view's `job.employer_offers` (AD-13):
// the title («Flere timer», «Ekstravakter»), the terms («12 t i uka fra juli · 2 t mer»), the
// warning when a yes would cut the summer job taken (on the warn tint), the preview while it
// is open (kroner left after spending each month and next month's free evenings, with the
// engine's warning under 50 free time), and the status line: «Tilbudet gjelder bare i juni.»,
// «Du sa ja takk.», «Du sa nei takk.», «Tilbudet gjaldt bare i juni.», or a no's reason.
//
// While it is open, «Ja takk» and «Nei takk» send `answer_work_offer` with the offer's kind;
// while one saves it reads «Lagrer …» (then «Prøver fortsatt …», EXPERIENCE «Still trying»)
// and the other is locked, offline both are locked and
// described by the offline bar, and with the engine's `locked_reason` (the turn lock) both
// are locked buttons with that reason. On success the answer is announced and focus goes to
// the status line, which now says the answer. A refusal (`offer_not_open`) is the chrome line.
import { useRouter } from "next/navigation";
import { useRef } from "react";
import type { PlayerView } from "@/shared/api/client";
import { savingMessage, sendAction, type PendingAction } from "@/shared/api/game";
import { LOGGED_OUT_HREF, offerAnsweredMessage } from "@/shared/api/messages";
import { Button } from "@/shared/ui/Button/Button";
import { announce } from "@/shared/ui/LiveRegion/announce";
import { LockedButton } from "@/shared/ui/LockedButton/LockedButton";
import { OFFLINE_BAR_ID } from "@/shared/ui/OfflineBar/OfflineBar";
import { PreviewLines } from "./JobOffer";
import styles from "./Job.module.css";

export const YES_LABEL = "Ja takk";
export const NO_LABEL = "Nei takk";

type JobPart = NonNullable<PlayerView["job"]>;
export type WorkOfferData = JobPart["employer_offers"][number];
type Answer = "yes" | "no";

type WorkOfferCardProps = {
  view: PlayerView;
  offer: WorkOfferData;
  pendingAction: PendingAction | null;
  offline: boolean;
  /** The title's id, which names the card. */
  headingId: string;
  /** The title's level: h3 under /jobb's «Fra sjefen», h2 in a thread. */
  level?: 2 | 3;
};

export function WorkOfferCard({
  view,
  offer,
  pendingAction,
  offline,
  headingId,
  level = 2,
}: WorkOfferCardProps) {
  const Title = level === 2 ? "h2" : "h3";
  const router = useRouter();
  const statusLine = useRef<HTMLParagraphElement>(null);
  const saving = pendingAction !== null;
  const sending = pendingAction?.action.type === "answer_work_offer" ? pendingAction.action : null;
  const answering = sending && sending.offer === offer.kind ? sending.answer : null;
  const open = offer.status === "open";

  async function answer(choice: Answer) {
    if (saving || offline || offer.locked_reason || !open) return;
    const outcome = await sendAction(
      { type: "answer_work_offer", offer: offer.kind, answer: choice },
      view,
    );
    if (outcome === "logged-out") {
      router.replace(LOGGED_OUT_HREF);
      return;
    }
    if (outcome !== "sent") return;
    announce(offerAnsweredMessage(choice));
    requestAnimationFrame(() => statusLine.current?.focus());
  }

  function button(choice: Answer, label: string, variant: "primary" | "secondary") {
    if (offer.locked_reason) {
      return (
        <LockedButton variant={variant} reason={offer.locked_reason}>
          {label}
        </LockedButton>
      );
    }
    const mine = answering === choice;
    return (
      <Button
        variant={variant}
        saving={mine}
        locked={offline || (saving && !mine)}
        aria-describedby={offline ? OFFLINE_BAR_ID : undefined}
        onClick={() => void answer(choice)}
      >
        {mine ? savingMessage(pendingAction) : label}
      </Button>
    );
  }

  return (
    <section className={styles.offer} aria-labelledby={headingId}>
      <Title id={headingId} className={styles.offerTitle}>
        {offer.title}
      </Title>
      <p className={styles.terms}>{offer.terms}</p>
      {offer.summer_warning && <p className={styles.warning}>{offer.summer_warning}</p>}
      {offer.preview && <PreviewLines preview={offer.preview} />}
      <p ref={statusLine} tabIndex={-1} className={styles.meta}>
        {offer.status_text}
      </p>
      {open && (
        <div className={`${styles.actions} ${styles.actionRow}`}>
          {button("yes", YES_LABEL, "primary")}
          {button("no", NO_LABEL, "secondary")}
        </div>
      )}
    </section>
  );
}
