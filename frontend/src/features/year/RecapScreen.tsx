// Surface 24, the recap (FR-16, UJ-2, UX-DR35; mockup V.velkommen; Story 4.3). A full-screen
// gate after a login, a completed reset or a break of `recap_threshold`: the wordmark and
// «Meny» (GateTop), the h1 («Hei igjen, <nickname>»), the lead, the selfie mirror as the
// player left it with the nickname as its marker, the facts card (the slices' `recap.facts`
// rows: where the player is and the current account; messages and the plan join with
// Stories 5.2 and 6.1), the teaser with its price against what the player has, and one
// button, «Fortsett i <month>». Every text and figure is the engine's `year.recap` (AD-13).
// The button only closes the gate in the page session (AD-17): nothing is sent, nothing
// ran while the player was away. The gate change announces the heading in the one live
// region, so nothing here has a `role="status"`.
import type { PlayerView } from "@/shared/api/client";
import { Button } from "@/shared/ui/Button/Button";
import { GateTop } from "@/shared/ui/GateTop/GateTop";
import { Icon } from "@/shared/ui/Icon/Icon";
import { Scene } from "@/shared/ui/Scene/Scene";
import styles from "./RecapScreen.module.css";
import { Teaser } from "./Teaser";

export type Recap = NonNullable<NonNullable<PlayerView["year"]>["recap"]>;

type RecapScreenProps = {
  view: PlayerView;
  recap: Recap;
  onContinue: () => void;
};

export function RecapScreen({ view, recap, onContinue }: RecapScreenProps) {
  return (
    <div className={styles.recap}>
      <GateTop />
      <h1 tabIndex={-1} className={styles.heading}>
        {recap.heading}
      </h1>
      <p className={styles.lead}>{recap.lead}</p>
      <div className={styles.scene}>
        <Scene
          art="selfie"
          alt={recap.scene.alt}
          marker={recap.scene.marker}
          look={view.life?.look}
          room={view.room}
        />
      </div>
      {recap.facts.length > 0 && (
        <dl className={styles.facts}>
          {recap.facts.map((fact) => (
            <div key={fact.id} className={styles.fact}>
              <dt>{fact.label}</dt>
              <dd>{fact.text}</dd>
            </div>
          ))}
        </dl>
      )}
      {recap.teaser && <Teaser teaser={recap.teaser} have={recap.have} />}
      <div className={styles.actions}>
        <Button variant="primary" block onClick={onContinue}>
          {recap.continue_label}
          <Icon name="arrow" />
        </Button>
      </div>
    </div>
  );
}
