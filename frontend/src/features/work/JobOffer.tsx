"use client";

// One job offer (FR-47, FR-48, FR-56; EXPERIENCE «Offer card», «No job»; DESIGN «Phone,
// bank and job»; Story 6.3), on /jobb and in the offer's thread on /mobil. Every text comes
// from the view's `job` part (AD-13): the title, the workplace and role, the terms («10 t i
// uka · 136,41 kr i timen · 5 911 kr i måneden»), when it starts, what it replaces, and the
// preview: kroner left after spending each month and next month's free evenings, with the
// engine's warning when free time falls under 50. «Ta jobben» sends `take_job` with the
// offer's option; while it saves it reads «Lagrer …», then «Prøver fortsatt …» once still
// trying (EXPERIENCE «Still trying», #378), offline it is locked and described by
// the offline bar, and with the engine's `locked_reason` (the setup, the last month, a
// finished life) it is a locked button with that reason. On success the take is
// announced with the job's start, and `onTaken` says where focus goes. A refusal
// (`job_held`, `invalid_option`) is the chrome line.
//
// Story 6.4: the summer job is an offer too («120 t i juli · 139,40 kr i timen · 16 728
// kr»). When July's job hours cut it, the engine's `cut_text` sits under the terms on the
// warn tint; when they fill the cap, `locked_reason` says why and «Ta jobben» is locked.
import { useRouter } from "next/navigation";
import type { PlayerView } from "@/shared/api/client";
import { savingMessage, sendAction, type PendingAction } from "@/shared/api/game";
import { LOGGED_OUT_HREF, jobTakenMessage } from "@/shared/api/messages";
import { Button } from "@/shared/ui/Button/Button";
import { announce } from "@/shared/ui/LiveRegion/announce";
import { LockedButton } from "@/shared/ui/LockedButton/LockedButton";
import { OFFLINE_BAR_ID } from "@/shared/ui/OfflineBar/OfflineBar";
import styles from "./Job.module.css";

export const TAKE_LABEL = "Ta jobben";

type JobPart = NonNullable<PlayerView["job"]>;
export type JobOfferData = JobPart["offers"][number];
export type JobPreview = JobOfferData["preview"];

/** The preview's sentences: kroner left, free evenings, and the warning when there is one. */
export function PreviewLines({ preview }: { preview: JobPreview }) {
  return (
    <>
      <p className={styles.preview}>
        {preview.left_text}. {preview.evenings_text}.
      </p>
      {preview.warning && <p className={styles.warning}>{preview.warning}</p>}
    </>
  );
}

type JobOfferProps = {
  view: PlayerView;
  offer: JobOfferData;
  pendingAction: PendingAction | null;
  offline: boolean;
  /** The title's id, which names the card. */
  headingId: string;
  /** The title's level: h3 under /jobb's «Ledige jobber», h2 in a thread. */
  level?: 2 | 3;
  /** Called after a take the server accepted, to move focus. */
  onTaken?: () => void;
};

export function JobOffer({
  view,
  offer,
  pendingAction,
  offline,
  headingId,
  level = 2,
  onTaken,
}: JobOfferProps) {
  const Title = level === 2 ? "h2" : "h3";
  const router = useRouter();
  const saving = pendingAction !== null;
  const takingThis =
    pendingAction?.action.type === "take_job" && pendingAction.action.option === offer.option;

  async function take() {
    if (saving || offline || offer.locked_reason) return;
    const outcome = await sendAction({ type: "take_job", option: offer.option }, view);
    if (outcome === "logged-out") {
      router.replace(LOGGED_OUT_HREF);
      return;
    }
    if (outcome !== "sent") return;
    announce(jobTakenMessage(offer.starts_text));
    requestAnimationFrame(() => onTaken?.());
  }

  return (
    <section className={styles.offer} aria-labelledby={headingId}>
      <Title id={headingId} className={styles.offerTitle}>
        {offer.title}
      </Title>
      <p className={styles.meta}>
        {offer.workplace} · {offer.role}
      </p>
      <p className={styles.terms}>{offer.terms}</p>
      {offer.cut_text && <p className={styles.warning}>{offer.cut_text}</p>}
      <p className={styles.meta}>{offer.starts_text}</p>
      {offer.replaces_text && <p className={styles.meta}>{offer.replaces_text}</p>}
      <PreviewLines preview={offer.preview} />
      <div className={styles.actions}>
        {offer.locked_reason ? (
          <LockedButton variant="primary" reason={offer.locked_reason}>
            {TAKE_LABEL}
          </LockedButton>
        ) : (
          <Button
            variant="primary"
            saving={takingThis}
            locked={offline || (saving && !takingThis)}
            aria-describedby={offline ? OFFLINE_BAR_ID : undefined}
            onClick={() => void take()}
          >
            {takingThis ? savingMessage(pendingAction) : TAKE_LABEL}
          </Button>
        )}
      </div>
    </section>
  );
}
