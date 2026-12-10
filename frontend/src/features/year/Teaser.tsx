// The teaser (FR-15; DESIGN «Locked post-it»), shared by the year end (surface 23, Story
// 4.1) and the recap (surface 24, Story 4.3): the next age unlock as a yellow, locked post-it
// with the name in Kalam and the age under it, and beside it the sentence with the price.
// The ending teaser and the boomerang hint (Story 5.5: an earlier choice comes back) have
// no name, so no post-it: yellow always means locked. The recap adds what the player has (`have`, current +
// savings) beside the price. Every text and figure is the engine's; only «Pris» and «Du
// har» are the frontend's chrome labels.
import type { PlayerView } from "@/shared/api/client";
import { Icon } from "@/shared/ui/Icon/Icon";
import styles from "./Teaser.module.css";

type YearPart = NonNullable<PlayerView["year"]>;
export type TeaserView = NonNullable<NonNullable<YearPart["end"]>["teaser"]>;
export type RecapHave = NonNullable<NonNullable<YearPart["recap"]>["have"]>;

export const NEXT_LABEL = "Neste";
export const PRICE_LABEL = "Pris";
export const HAVE_LABEL = "Du har";

type TeaserProps = {
  teaser: TeaserView;
  /** What the player has against the price (the recap); left out on the year end. */
  have?: RecapHave | null;
};

export function Teaser({ teaser, have }: TeaserProps) {
  return (
    <section className={styles.teaser} aria-label={NEXT_LABEL}>
      {teaser.name && (
        <div className={styles.postit}>
          <span className={styles.lock} aria-hidden="true">
            <Icon name="lock" size="sm" />
          </span>
          <h2 className={styles.postitName}>{teaser.name}</h2>
          {teaser.age_text && <p>{teaser.age_text}</p>}
        </div>
      )}
      <p className={styles.sentence}>
        {teaser.sentence}
        {teaser.price_text && (
          <>
            {" "}
            <span className={styles.figure}>
              {PRICE_LABEL}: <b>{teaser.price_text}</b>
            </span>
          </>
        )}
        {teaser.price_text && have && (
          <>
            {" "}
            <span className={styles.figure}>
              {HAVE_LABEL}: <b>{have.text}</b>
            </span>
          </>
        )}
      </p>
    </section>
  );
}
