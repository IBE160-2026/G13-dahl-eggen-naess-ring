"use client";

// Surface 12, «Hendelse» (FR-13, FR-45; mockup V.hendelse; Story 2.5). The month's event:
// the timeline (inert, no links), the dimmed mirror with the nickname, the heading «Hva
// gjør du?», the event's text, what the player has (current account, savings, debt and
// fixed costs) and the options, each with its engine-formatted kroner. Every text and
// amount comes from the engine. An option the engine marks locked can't be chosen: it is
// aria-disabled with a lock and reads what it lacks («Mangler …») through
// `aria-describedby`. A tap sends the choice once; while it saves, the chosen option reads
// «Lagrer …» and keeps focus, and every option is aria-disabled. A refusal or a network
// failure shows its chrome line under the options. «Meny» stays a live link over the gate.
// The page title is the event's title; the one focus manager sets it. Which option is saving
// comes from the store's pending action, so a screen that remounts mid-save shows it
// (Story 2.8); after `saving_notice_s` it reads «Prøver fortsatt …» and «Prøv igjen» shows
// in the chrome line. Offline, every option is locked and described by the offline bar.
// «Tidligere valg» (UX-DR15, Story 9.2) sits under the event's text when the event is a
// follow-up of an earlier choice (`earlier`): `life` can't import `explain`, so the route
// looks it up and passes it in.
import { useRouter } from "next/navigation";
import type { PlayerView } from "@/shared/api/client";
import { retryNow, sendAction, type PendingAction } from "@/shared/api/game";
import { LOGGED_OUT_HREF } from "@/shared/api/messages";
import { ChromeLine } from "@/shared/ui/ChromeLine/ChromeLine";
import { EventOption, EventOptions } from "@/shared/ui/EventOption/EventOption";
import { GateTop } from "@/shared/ui/GateTop/GateTop";
import { OFFLINE_BAR_ID } from "@/shared/ui/OfflineBar/OfflineBar";
import { PastChoiceNote, type PastChoice } from "@/shared/ui/PastChoiceNote/PastChoiceNote";
import { Scene, type SceneRoom } from "@/shared/ui/Scene/Scene";
import { Timeline } from "@/shared/ui/Timeline/Timeline";
import styles from "./EventScreen.module.css";

/** The facts' group name (mockup `aria-label="Dette har du"`). */
export const FACTS_LABEL = "Dette har du";

type EventPart = NonNullable<PlayerView["event"]>;

type EventScreenProps = {
  view: PlayerView;
  event: EventPart;
  /** The view's room (`view.room`), passed down by the route (FR-34). */
  room?: SceneRoom | null;
  /** The «Tidligere valg» note naming the choice that brought a follow-up, or none. */
  earlier?: PastChoice | null;
  pendingAction: PendingAction | null;
  offline: boolean;
  chrome: string | null;
};

export function EventScreen({
  view,
  event,
  room,
  earlier,
  pendingAction,
  offline,
  chrome,
}: EventScreenProps) {
  const router = useRouter();
  const action = pendingAction?.action;
  const saving = action?.type === "event_choice" ? action.option : null;
  const stillTrying = pendingAction?.stillTrying ?? false;
  const locked = pendingAction !== null || offline;

  async function choose(option: number) {
    if (locked) return;
    const outcome = await sendAction({ type: "event_choice", option }, view);
    if (outcome === "logged-out") router.replace(LOGGED_OUT_HREF);
  }

  return (
    <div className={styles.screen}>
      <GateTop />
      {view.calendar && <Timeline calendar={view.calendar} inert />}
      <Scene
        art="selfie"
        alt={event.scene.alt}
        marker={event.scene.marker}
        look={view.life?.look}
        room={room}
        dim
      />
      <h1 tabIndex={-1} className={styles.heading}>
        {event.heading}
      </h1>
      <p className={styles.text}>{event.text}</p>
      <PastChoiceNote note={earlier} className={styles.note} />
      <dl className={styles.facts} aria-label={FACTS_LABEL}>
        {event.facts.map((fact) => (
          <div key={fact.key} className={styles.fact}>
            <dt>{fact.label}</dt>
            <dd>{fact.text}</dd>
          </div>
        ))}
      </dl>
      <EventOptions>
        {event.options.map((option) => (
          <EventOption
            key={option.option}
            text={option.text}
            amountText={option.amount_text}
            saving={saving === option.option}
            stillTrying={stillTrying}
            locked={locked}
            unavailable={option.locked}
            reason={option.locked ? option.missing_text : null}
            describedBy={offline ? OFFLINE_BAR_ID : null}
            onChoose={() => void choose(option.option)}
          />
        ))}
      </EventOptions>
      {(chrome || stillTrying) && (
        <ChromeLine className={styles.chromeGap} onRetry={stillTrying ? retryNow : undefined}>
          {chrome}
        </ChromeLine>
      )}
    </div>
  );
}
