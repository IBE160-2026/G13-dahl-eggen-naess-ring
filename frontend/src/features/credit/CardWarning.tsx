"use client";

// Surface 20, the card warning (FR-31, UX-DR27; mockup V.kort; Story 7.6). The month's event
// when a card bill wasn't paid in full: the timeline (inert), the dimmed mirror, the reason
// as the heading («Du kunne ikke betale hele kortregningen» or that the player chose to pay
// part of it; never scolding, NFR-8), a teaching line, the facts card (the bill, this
// month's interest, what is owed now, the yearly rate, and what paying only «minstebeløpet»
// takes, with an (i) that opens a sheet) and the options the engine says are possible now,
// each with what it does under it. Every text and figure comes from the engine. A tap sends
// the answer once; while it saves the option reads «Lagrer …» and keeps focus and every
// option is aria-disabled, as on the event screen. A refusal or a network failure shows its
// chrome line under the options. The page title is the heading; the route's focus manager
// sets it and announces it (NFR-2). After the answer the hub follows, except after «Spør
// mamma om hjelp» (Story 7.4): the warning stays open, mum's answer is the option's sub
// line, and it is announced.
import { useRouter } from "next/navigation";
import { useId, useState } from "react";
import type { PlayerView } from "@/shared/api/client";
import { retryNow, sendAction, type PendingAction } from "@/shared/api/game";
import { LOGGED_OUT_HREF } from "@/shared/api/messages";
import { getSnapshot } from "@/shared/api/store";
import { Button } from "@/shared/ui/Button/Button";
import { ChromeLine } from "@/shared/ui/ChromeLine/ChromeLine";
import { EventOption, EventOptions } from "@/shared/ui/EventOption/EventOption";
import { GateTop } from "@/shared/ui/GateTop/GateTop";
import { Icon } from "@/shared/ui/Icon/Icon";
import { announce } from "@/shared/ui/LiveRegion/announce";
import { OFFLINE_BAR_ID } from "@/shared/ui/OfflineBar/OfflineBar";
import { Scene, type SceneRoom } from "@/shared/ui/Scene/Scene";
import { Sheet } from "@/shared/ui/Sheet/Sheet";
import { Timeline } from "@/shared/ui/Timeline/Timeline";
import styles from "./CardWarning.module.css";

/** The sheet's close button, as on the other info sheets. */
export const SHEET_OK = "Skjønner";

export type CardWarningPart = NonNullable<
  NonNullable<NonNullable<PlayerView["credit"]>["card"]>["warning"]
>;
type WarningOption = CardWarningPart["options"][number]["option"];

type CardWarningProps = {
  view: PlayerView;
  warning: CardWarningPart;
  /** The view's room (`view.room`), passed down by the route (FR-34); required, so a
   * surface that forgets it fails the type check rather than showing an empty room (#289). */
  room: SceneRoom | null;
  pendingAction: PendingAction | null;
  offline: boolean;
  chrome: string | null;
};

export function CardWarning({
  view,
  warning,
  room,
  pendingAction,
  offline,
  chrome,
}: CardWarningProps) {
  const router = useRouter();
  const [infoOpen, setInfoOpen] = useState(false);
  const infoId = useId();
  const action = pendingAction?.action;
  const saving = action?.type === "answer_card_warning" ? action.option : null;
  const stillTrying = pendingAction?.stillTrying ?? false;
  const locked = pendingAction !== null || offline;
  // The facts card is named by its first row, the bill, in the engine's words.
  const factsLabel = warning.rows[0]?.label;

  async function answer(option: WarningOption) {
    if (locked) return;
    const outcome = await sendAction({ type: "answer_card_warning", option }, view);
    if (outcome === "logged-out") router.replace(LOGGED_OUT_HREF);
    if (outcome !== "sent" || option !== "ask_family") return;
    const open = getSnapshot().envelope?.state.credit?.card?.warning;
    const asked = open?.options.find((o) => o.option === "ask_family");
    if (asked?.sub) announce(asked.sub);
  }

  return (
    <div className={styles.screen}>
      <GateTop />
      {view.calendar && <Timeline calendar={view.calendar} inert />}
      <Scene
        art="selfie"
        alt={warning.scene_alt}
        marker={warning.marker}
        look={view.life?.look}
        room={room}
        dim
      />
      <h1 tabIndex={-1} className={styles.heading}>
        {warning.heading}
      </h1>
      <p className={styles.text}>{warning.teaching}</p>
      <dl className={styles.facts} aria-label={factsLabel}>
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
      <EventOptions>
        {warning.options.map((option) => (
          <EventOption
            key={option.option}
            text={option.text}
            amountText=""
            saving={saving === option.option}
            stillTrying={stillTrying}
            locked={locked}
            reason={option.sub}
            describedBy={offline ? OFFLINE_BAR_ID : null}
            onChoose={() => void answer(option.option)}
          />
        ))}
      </EventOptions>
      {(chrome || stillTrying) && (
        <ChromeLine className={styles.chromeGap} onRetry={stillTrying ? retryNow : undefined}>
          {chrome}
        </ChromeLine>
      )}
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
    </div>
  );
}
