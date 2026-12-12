// Surface 25, the ending at 20 (FR-41, FR-43, UX-DR21, UX-DR34; mockup V.slutt, slutt-hul,
// slutt-ikke, slutt-tap; Story 4.4). A full-screen gate once the life is `completed`, and
// where a login lands after it: the wordmark and «Meny» (GateTop), the mirror with the
// player's look and room (glad for a real win and a goal not reached, the selfie for a
// hollow win and a loss) with «20 år» as marker, the h1 and its one sentence, the facts card
// (the goal's measure against the livsmål, average wellbeing against the trivselsmål with a
// past-tense status pill, the debt), the note naming a trigger first true in month 60, and
// one «Spill på nytt». Every text, figure and band is the engine's `year.ending` (AD-13);
// the pill's dot is hidden from screen readers and the word is always there, so the colour
// is never the only signal.
//
// Story 4.5: «Valgene som betydde mest», a section with its h2 and one native `<details>` per
// choice (mockup `.choice-d`): the chevron, the title and the signed amount in the summary;
// opened, the «if you had chosen differently» line and the tip as a meta line. The
// section is left out when the engine lists no choice.
//
// «Spill på nytt» (Story 4.6) only sets the page session's `playAgain` (`onPlayAgain`): the
// start screens follow, and only the life-goal screen sends the start (AD-17), which replaces
// the completed life. Nothing is sent from here, so it works offline too.
//
// The gate's chrome line (AD-17; «Spillet ble oppdatert på en annen enhet.»), which
// FocusManager reads after the heading, shows under «Spill på nytt» (#378). It has no «Prøv
// igjen»: this screen sends nothing.
//
// Story 6.2: the planned activities month 60's end dropped are listed as «Ble ikke noe av»
// note cards before the button, since no month follows to show them (the plan's `dropped`).
//
// Story 9.3: «Forenklet» D15 (how «if you had chosen differently» is worked out) as a note
// under the lead the first time, then behind the (i) beside the h1. /hjem passes the
// screen's disclosures in, since this slice can't import `explain`.
import { useId } from "react";
import type { PlayerView } from "@/shared/api/client";
import { DROPPED_NOTES_LABEL } from "@/shared/api/messages";
import { Button } from "@/shared/ui/Button/Button";
import { ChromeLine } from "@/shared/ui/ChromeLine/ChromeLine";
import {
  DisclosureInfo,
  DisclosureNote,
  HeadingRow,
  type ScreenDisclosures,
} from "@/shared/ui/Disclosure/Disclosure";
import { GateTop } from "@/shared/ui/GateTop/GateTop";
import { Icon } from "@/shared/ui/Icon/Icon";
import { NoteCards, droppedNotes } from "@/shared/ui/NoteCards/NoteCards";
import { Scene } from "@/shared/ui/Scene/Scene";
import styles from "./EndingScreen.module.css";

export type Ending = NonNullable<NonNullable<PlayerView["year"]>["ending"]>;

export const PLAY_AGAIN_LABEL = "Spill på nytt";

type EndingScreenProps = {
  view: PlayerView;
  ending: Ending;
  /** «Spill på nytt»: the start screens show (the store's `playAgain`). */
  onPlayAgain: () => void;
  /** The ending's «Forenklet» disclosures (Story 9.3); none when left out. */
  disclosures?: ScreenDisclosures;
  /** The gate's chrome line, shown under «Spill på nytt»; none when null. */
  chrome?: string | null;
};

const NO_DISCLOSURES: ScreenDisclosures = { screen: "ending", note: null, seen: [] };

export function EndingScreen({
  view,
  ending,
  onPlayAgain,
  disclosures = NO_DISCLOSURES,
  chrome = null,
}: EndingScreenProps) {
  const choicesId = useId();
  return (
    <div className={styles.ending}>
      <GateTop />
      <Scene
        art={ending.scene_art}
        alt={ending.scene.alt}
        marker={ending.scene.marker}
        look={view.life?.look}
        room={view.room}
      />
      <HeadingRow className={styles.headingRow}>
        <h1 tabIndex={-1} className={styles.heading}>
          {ending.heading}
        </h1>
        <DisclosureInfo disclosures={disclosures} />
      </HeadingRow>
      <p className={styles.lead}>{ending.lead}</p>
      <DisclosureNote disclosures={disclosures} />
      <dl className={styles.facts}>
        {ending.facts.map((fact) => (
          <div key={fact.id} className={styles.fact}>
            <dt>
              {fact.label}
              {fact.sub && (
                <>
                  {" "}
                  <small className={styles.sub}>{fact.sub}</small>
                </>
              )}
            </dt>
            <dd>
              {fact.band ? (
                <span className={styles.pill} data-band={fact.band}>
                  <span className={styles.dot} data-band={fact.band} aria-hidden="true" />
                  {fact.text}
                </span>
              ) : (
                fact.text
              )}
            </dd>
          </div>
        ))}
      </dl>
      {ending.note && <p className={styles.note}>{ending.note}</p>}
      {ending.choices.length > 0 && (
        <section className={styles.choices} aria-labelledby={choicesId}>
          <h2 id={choicesId} className={styles.choicesHeading}>
            {ending.choices_heading}
          </h2>
          <div className={styles.stack}>
            {ending.choices.map((choice) => (
              <details key={choice.id} className={styles.choice}>
                <summary>
                  <Icon name="chev" className={styles.chev} />
                  <span>{choice.title}</span>
                  <span className={styles.amount}>{choice.amount_text}</span>
                </summary>
                <div className={styles.choiceBody}>
                  <p>{choice.line}</p>
                  {choice.tip && <p className={styles.tip}>{choice.tip}</p>}
                </div>
              </details>
            ))}
          </div>
        </section>
      )}
      <NoteCards notes={droppedNotes(view)} name={DROPPED_NOTES_LABEL} className={styles.dropped} />
      <div className={styles.actions}>
        <Button variant="primary" block onClick={onPlayAgain}>
          {PLAY_AGAIN_LABEL}
        </Button>
      </div>
      {chrome && <ChromeLine className={styles.chromeGap}>{chrome}</ChromeLine>}
    </div>
  );
}
