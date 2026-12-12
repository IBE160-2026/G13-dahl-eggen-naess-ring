"use client";

// What answers an invitation in its thread (FR-53, FR-55, UX-DR17; EXPERIENCE «Message»,
// «No free evening»; Story 6.2). The phone slice never imports `work` (AD-21), so /mobil's
// route finds the invited activity in the plan's list (`view.plan.activities`, by the row's
// `activity`) and passes this card to the thread as its `answer`.
//
// While the invitation's month is open, the card shows the activity with the engine's
// invitation line, cost and effect, and its two actions: «Legg i planen» sends
// `place_activity` with no evening (the first free one) and the plan's version, and «Nei
// takk» goes back to the inbox and sends nothing. «Legg i planen» is locked with the plan's
// reason (the turn, no free evening, «Mangler 249 kr»), offline, and while an action saves.
// Once placed the card gives way to «Lagt i planen.», which takes focus, and the place is
// announced with its evening. After its month the invitation reads «Invitasjonen gjaldt
// bare i <måned>.». Every game text and figure comes from the view (AD-13); the labels
// here are UI chrome.
import { useRouter } from "next/navigation";
import { forwardRef } from "react";
import type { PlayerView } from "@/shared/api/client";
import { savingMessage, sendAction, type PendingAction } from "@/shared/api/game";
import {
  INVITATION_DECLINE,
  INVITATION_PLACE,
  INVITATION_PLACED,
  INVITATION_UNAVAILABLE,
  LOGGED_OUT_HREF,
  activityPlacedMessage,
  invitationOverText,
} from "@/shared/api/messages";
import { getSnapshot } from "@/shared/api/store";
import { Button } from "@/shared/ui/Button/Button";
import { announce } from "@/shared/ui/LiveRegion/announce";
import { LockedButton } from "@/shared/ui/LockedButton/LockedButton";
import { OFFLINE_BAR_ID } from "@/shared/ui/OfflineBar/OfflineBar";
import styles from "./Job.module.css";

/** Where «Nei takk» goes: the inbox. */
export const INBOX_HREF = "/mobil";

type PlanActivity = NonNullable<PlayerView["plan"]>["activities"][number];

type InvitationAnswerProps = {
  view: PlayerView;
  /** The invited activity in the plan's list; null when it isn't there (not this month). */
  activity: PlanActivity | null;
  /** The month name the invitation arrived in, for the line after its month. */
  monthName: string;
  /** Whether the invitation's month is the open one. */
  current: boolean;
  pendingAction: PendingAction | null;
  offline: boolean;
  /** Called after a place the server accepted, to move focus. */
  onPlaced?: () => void;
};

export const InvitationAnswer = forwardRef<HTMLParagraphElement, InvitationAnswerProps>(
  function InvitationAnswer(
    { view, activity, monthName, current, pendingAction, offline, onPlaced },
    lineRef,
  ) {
    const router = useRouter();
    if (!current) {
      return (
        <p ref={lineRef} tabIndex={-1}>
          {invitationOverText(monthName)}
        </p>
      );
    }
    if (!activity) {
      // Its own month, but the activity isn't in the plan's list: the plan's reason if it
      // has one, else a neutral line; never «gjaldt bare i …» (review of #389).
      return (
        <p ref={lineRef} tabIndex={-1}>
          {view.plan?.locked_reason ?? INVITATION_UNAVAILABLE}
        </p>
      );
    }
    if (activity.placed) {
      return (
        <p ref={lineRef} tabIndex={-1}>
          {INVITATION_PLACED}
        </p>
      );
    }
    const saving = pendingAction !== null;
    const placing =
      pendingAction?.action.type === "place_activity" &&
      pendingAction.action.activity === activity.id;
    const lock = view.plan?.locked_reason ?? activity.locked_reason;
    const headingId = `invitation-${activity.id}`;

    async function place(id: string) {
      if (saving || offline || lock) return;
      const outcome = await sendAction(
        { type: "place_activity", activity: id, slot: null, plan_version: view.plan_version },
        view,
      );
      if (outcome === "logged-out") {
        router.replace(LOGGED_OUT_HREF);
        return;
      }
      if (outcome !== "sent") return;
      const evening = getSnapshot().envelope?.state.plan?.evenings.find((e) => e.activity === id);
      if (evening) announce(activityPlacedMessage(evening.title, evening.label));
      requestAnimationFrame(() => onPlaced?.());
    }

    return (
      <section className={styles.offer} aria-labelledby={headingId}>
        <h2 id={headingId} className={styles.offerTitle}>
          {activity.title}
        </h2>
        {activity.invitation && <p className={styles.meta}>{activity.invitation}</p>}
        <p className={styles.terms}>{activity.meta}</p>
        <p className={styles.preview}>{activity.description}</p>
        <div className={`${styles.actions} ${styles.actionRow}`}>
          {lock ? (
            <LockedButton variant="primary" reason={lock}>
              {INVITATION_PLACE}
            </LockedButton>
          ) : (
            <Button
              variant="primary"
              saving={placing}
              locked={offline || (saving && !placing)}
              aria-describedby={offline ? OFFLINE_BAR_ID : undefined}
              onClick={() => void place(activity.id)}
            >
              {placing ? savingMessage(pendingAction) : INVITATION_PLACE}
            </Button>
          )}
          <Button variant="secondary" href={INBOX_HREF}>
            {INVITATION_DECLINE}
          </Button>
        </div>
      </section>
    );
  },
);
