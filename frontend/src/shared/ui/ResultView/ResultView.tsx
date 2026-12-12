// A choice's result (surface 13; mockup V.resultat): the timeline, the glad mirror with
// the option's marker, the heading, the money chips and the list «Hva endret seg», then
// «Fortsett». «Meny» stays a live link over the gate, as on surfaces 05 and 07 (AD-17).
// Every text and amount comes from the engine; the mirror figure wears the view's look.
// A chip's kind (saved, spent, received, and the wellbeing kinds stress and social) only
// picks its colour key; stress and social keep the neutral key on purpose (Story 2.7). The
// chips are the shared MoneyChip (Story 3.1).
// The chips get no `role="status"`: the gate change announces the heading in the one
// live region. The room (FR-34, Story 8.1) is the view's `room` part: the mirror shows its
// layers, its text alternative for this result (what changed first, then every belonging)
// follows the scene's own, and its line («Mobilen er sprukket nå.», or «Rommet er som
// før.») ends the outcome list. The timeline's «Året ›» and its month bar lead to /aaret
// (Story 4.2). «Hvorfor?» (surface 14, Story 9.1) sits between the chips and the outcome
// list, as in the mockup, with the engine's explanation for this result (`why`, from the
// route); a result with none shows no button. «Tidligere valg» (UX-DR15, Story 9.2) sits
// between the chips and «Hvorfor?», as in the mockup, when the engine traces the result
// back to an earlier choice (`earlier`, from the route); else nothing shows. A slice's own
// lines for this result (`extraOutcomes`, from the route: Story 7.2's «Betalt med kortet.»
// or the card declined) follow the room's line at the end of the outcome list.
import type { components } from "@/shared/api/schema";
import { Button } from "@/shared/ui/Button/Button";
import { GateTop } from "@/shared/ui/GateTop/GateTop";
import { Icon } from "@/shared/ui/Icon/Icon";
import { MoneyChip, type MoneyKey } from "@/shared/ui/MoneyChip/MoneyChip";
import { PastChoiceNote, type PastChoice } from "@/shared/ui/PastChoiceNote/PastChoiceNote";
import { Scene, type SceneRoom } from "@/shared/ui/Scene/Scene";
import { Timeline, YEAR_HREF, type Calendar } from "@/shared/ui/Timeline/Timeline";
import { Why, type WhyLine } from "@/shared/ui/Why/Why";
import styles from "./ResultView.module.css";

export type ResultEntry = components["schemas"]["ResultView"];
export type Room = components["schemas"]["RoomPart"];
export type Outcome = ResultEntry["outcomes"][number];

export const CHANGES_LABEL = "Hva endret seg";
export const CONTINUE_LABEL = "Fortsett";

const OUTCOME_ICONS = { up: "check", down: "down", same: "dash" } as const;

/** A result chip's kind picks only its colour key (MoneyChip, Story 3.1). */
const CHIP_KEYS: Record<ResultEntry["chips"][number]["kind"], MoneyKey> = {
  saved: "neutral",
  spent: "out",
  received: "in",
  stress: "neutral",
  social: "neutral",
};

type ResultViewProps = {
  result: ResultEntry;
  calendar: Calendar | null;
  /** The view's look (`view.life.look`); the scene falls back to `look-1`. */
  look?: string;
  /** The view's room (`view.room`), passed down by the route; required, so a surface that
   * forgets it fails the type check rather than showing an empty room (#289). */
  room: Room | null;
  /** «Hvorfor?»'s lines for this result (the view's `explain` part), passed down by the route. */
  why?: readonly WhyLine[];
  /** The «Tidligere valg» note for this result (the view's `explain` part), or none. */
  earlier?: PastChoice | null;
  /** More lines for this result from another part of the view, passed down by the route. */
  extraOutcomes?: readonly Outcome[];
  onContinue: () => void;
};

export function ResultView({
  result,
  calendar,
  look,
  room,
  why,
  earlier,
  extraOutcomes,
  onContinue,
}: ResultViewProps) {
  const roomResult = room?.results.find((entry) => entry.result_id === result.id);
  const sceneRoom: SceneRoom | null = room
    ? { layers: room.layers, alt: roomResult?.alt ?? room.alt }
    : null;
  const outcomes = [...result.outcomes, ...(roomResult?.outcomes ?? []), ...(extraOutcomes ?? [])];
  return (
    <div className={styles.result}>
      <GateTop />
      {calendar && <Timeline calendar={calendar} yearHref={YEAR_HREF} />}
      <Scene
        art="glad"
        alt={result.scene.alt}
        marker={result.scene.marker}
        look={look}
        room={sceneRoom}
      />
      <h1 tabIndex={-1} className={styles.heading}>
        {result.heading}
      </h1>
      {result.chips.length > 0 && (
        <div className={styles.chips}>
          {result.chips.map((chip) => (
            <MoneyChip key={chip.kind} moneyKey={CHIP_KEYS[chip.kind]} text={chip.text} />
          ))}
        </div>
      )}
      <PastChoiceNote note={earlier} className={styles.note} />
      {why && <Why lines={why} />}
      <ul className={styles.outcomes} aria-label={CHANGES_LABEL}>
        {outcomes.map((outcome, index) => (
          <li key={`${index}:${outcome.text}`} data-direction={outcome.direction}>
            <span className={styles.icon}>
              <Icon name={OUTCOME_ICONS[outcome.direction]} size="sm" />
            </span>
            {outcome.text}
          </li>
        ))}
      </ul>
      <div className={styles.actions}>
        <Button variant="primary" block onClick={onContinue}>
          {CONTINUE_LABEL}
          <Icon name="arrow" />
        </Button>
      </div>
    </div>
  );
}
