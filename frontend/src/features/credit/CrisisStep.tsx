"use client";

// Surface 21, the crisis step (FR-32b, FR-32c, FR-31, FR-27, UX-DR27; Story 7.7). The open
// crisis month's step, a Hjem gate before the event (a crisis month has no event of its own):
// the timeline (inert), the dimmed mirror, the event's title as the h1 and its text, the
// counter («Valg 1 av maks 3») with its three step pills (hidden from screen readers),
// the step's text with what is owed, what is owed as a bold figure, the triggers true now,
// the card warning's figures when the warning is due this month (FR-31: the crisis shows
// them first; «minstebeløpet» has the warning's (i) and sheet), and the options the engine
// offers now, each with when it lands («Skjer nå», «Gjelder fra mai») and what it brings
// now. Family's answer shows under «Spør mamma om hjelp» once asked, and is announced.
// Every text and figure comes from the engine's `crisis.step` (AD-13). A tap sends
// `crisis_choice` once; while it saves, the option reads «Lagrer …» and keeps focus and every
// option is aria-disabled, as on the event screen. A refusal or a network failure shows its
// chrome line under the options. The page title is the h1; the route's focus manager sets it
// and announces it (NFR-2), and its key holds the step, so each step moves focus to the h1
// again.
//
// «Forenklet» D20 (the payment plan, #426): while the step offers «Del opp hele kortgjelden»
// the engine lists D20 on the screen `crisis`; it shows as a note under the event's text the
// first time, then behind the (i) beside the h1. /hjem passes the screen's disclosures in,
// since this slice can't import `explain`.
import { useRouter } from "next/navigation";
import { useId, useState } from "react";
import type { PlayerView } from "@/shared/api/client";
import { retryNow, sendAction, type PendingAction } from "@/shared/api/game";
import { LOGGED_OUT_HREF } from "@/shared/api/messages";
import { getSnapshot } from "@/shared/api/store";
import { Button } from "@/shared/ui/Button/Button";
import { ChromeLine } from "@/shared/ui/ChromeLine/ChromeLine";
import {
  DisclosureInfo,
  DisclosureNote,
  HeadingRow,
  type ScreenDisclosures,
} from "@/shared/ui/Disclosure/Disclosure";
import { EventOption, EventOptions } from "@/shared/ui/EventOption/EventOption";
import { GateTop } from "@/shared/ui/GateTop/GateTop";
import { Icon } from "@/shared/ui/Icon/Icon";
import { announce } from "@/shared/ui/LiveRegion/announce";
import { OFFLINE_BAR_ID } from "@/shared/ui/OfflineBar/OfflineBar";
import { Scene, type SceneRoom } from "@/shared/ui/Scene/Scene";
import { Sheet } from "@/shared/ui/Sheet/Sheet";
import { Timeline } from "@/shared/ui/Timeline/Timeline";
import { SHEET_OK } from "./CardWarning";
import styles from "./Crisis.module.css";

export type CrisisStepPart = NonNullable<NonNullable<PlayerView["crisis"]>["step"]>;
type CrisisOptionId = CrisisStepPart["options"][number]["id"];

type CrisisStepProps = {
  view: PlayerView;
  step: CrisisStepPart;
  /** The view's room (`view.room`), passed down by the route (FR-34); required, so a
   * surface that forgets it fails the type check rather than showing an empty room (#289). */
  room: SceneRoom | null;
  pendingAction: PendingAction | null;
  offline: boolean;
  chrome: string | null;
  /** The crisis step's «Forenklet» disclosures (D20, #426); none when left out. */
  disclosures?: ScreenDisclosures;
};

const NO_DISCLOSURES: ScreenDisclosures = { screen: "crisis", note: null, seen: [] };

export function CrisisStep({
  view,
  step,
  room,
  pendingAction,
  offline,
  chrome,
  disclosures = NO_DISCLOSURES,
}: CrisisStepProps) {
  const router = useRouter();
  const [infoOpen, setInfoOpen] = useState(false);
  const infoId = useId();
  const warning = step.warning;
  const action = pendingAction?.action;
  const saving = action?.type === "crisis_choice" ? action.option : null;
  const stillTrying = pendingAction?.stillTrying ?? false;
  const locked = pendingAction !== null || offline;

  async function choose(option: CrisisOptionId) {
    if (locked) return;
    const outcome = await sendAction({ type: "crisis_choice", option }, view);
    if (outcome === "logged-out") router.replace(LOGGED_OUT_HREF);
    if (outcome !== "sent" || option !== "ask_family") return;
    // Family's answer is read out; the step's key changes only when a step was used.
    const open = getSnapshot().envelope?.state.crisis?.step;
    const asked = open?.options.find((o) => o.id === "ask_family");
    if (asked?.note) announce(asked.note);
  }

  return (
    <div className={styles.screen}>
      <GateTop />
      {view.calendar && <Timeline calendar={view.calendar} inert />}
      <Scene
        art="selfie"
        alt={step.scene_alt}
        marker={step.marker}
        look={view.life?.look}
        room={room}
        dim
      />
      <div className={styles.steps}>
        <p className={styles.counter}>{step.counter}</p>
        {/* The three step pills (UX-DR27): the counter says it in words, so they are hidden. */}
        <ol className={styles.pills} aria-hidden="true">
          {Array.from({ length: step.steps_max }, (_, index) => (
            <li
              key={index}
              className={index < step.step ? styles.pillReached : styles.pill}
              data-reached={index < step.step}
            />
          ))}
        </ol>
      </div>
      <HeadingRow className={styles.headingRow}>
        <h1 tabIndex={-1} className={styles.heading}>
          {step.title}
        </h1>
        <DisclosureInfo disclosures={disclosures} />
      </HeadingRow>
      <p className={styles.text}>{step.text}</p>
      <DisclosureNote disclosures={disclosures} />
      <p className={styles.text}>{step.step_text}</p>
      <dl className={styles.facts}>
        <div className={styles.fact}>
          <dt>{step.owed_label}</dt>
          <dd>{step.owed_text}</dd>
        </div>
        {step.triggers.length > 0 && (
          <div className={styles.fact}>
            <dt>{step.triggers_label}</dt>
            <dd className={styles.plain}>
              <ul className={styles.triggers}>
                {step.triggers.map((trigger) => (
                  <li key={trigger}>{trigger}</li>
                ))}
              </ul>
            </dd>
          </div>
        )}
      </dl>
      {warning && (
        <section className={styles.warning} aria-labelledby="crisis-warning">
          <h2 id="crisis-warning" className={styles.subheading}>
            {warning.heading}
          </h2>
          <dl className={styles.facts}>
            {warning.rows.map((row) => (
              <div key={row.key} className={styles.fact}>
                <dt>
                  {row.label}
                  {row.info && (
                    <button
                      type="button"
                      className={styles.info}
                      aria-haspopup="dialog"
                      aria-label={warning.info.label}
                      onClick={() => setInfoOpen(true)}
                    >
                      <Icon name="info" size="sm" />
                    </button>
                  )}
                </dt>
                <dd>{row.value}</dd>
              </div>
            ))}
          </dl>
        </section>
      )}
      <h2 className={styles.subheading}>{step.options_label}</h2>
      <EventOptions>
        {step.options.map((option) => (
          <EventOption
            key={option.id}
            text={option.label}
            amountText={option.amount_text ?? ""}
            saving={saving === option.id}
            stillTrying={stillTrying}
            locked={locked}
            reason={[option.lands, option.note].filter(Boolean).join(" ")}
            describedBy={offline ? OFFLINE_BAR_ID : null}
            onChoose={() => void choose(option.id)}
          />
        ))}
      </EventOptions>
      {(chrome || stillTrying) && (
        <ChromeLine className={styles.chromeGap} onRetry={stillTrying ? retryNow : undefined}>
          {chrome}
        </ChromeLine>
      )}
      {warning && (
        <Sheet
          open={infoOpen}
          onClose={() => setInfoOpen(false)}
          title={warning.info.title}
          describedBy={infoId}
        >
          <p id={infoId}>{warning.info.text}</p>
          <div className={styles.sheetActions}>
            <Button variant="secondary" block onClick={() => setInfoOpen(false)}>
              {SHEET_OK}
            </Button>
          </div>
        </Sheet>
      )}
    </div>
  );
}
