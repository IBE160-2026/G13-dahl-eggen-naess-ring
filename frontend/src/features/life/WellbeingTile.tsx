"use client";

// The hub's wellbeing tile (surface 08/18, FR-33, UX-DR13; DESIGN «Wellbeing tile», mockup
// V.hjem; Story 2.7). From top to bottom: «Trivsel» with an (i) that opens a sheet on the
// trivselsmål, the score out of 100 with a status pill (dot and word), three bars (Stress,
// Fritid, Sosialt), each with a dot, its value and a word, and the footer. Every word,
// figure and band comes from the view: the frontend never computes or bands a figure
// (AD-13). The dots are hidden from screen readers and the word is always there, so
// nothing rests on colour alone; the bar track is decorative. The tile is not a link, so
// it has no hover outline. Until Epic 3's bank tile sits beside it, it is full width.
//
// Story 6.2 (UX-DR13): the figures are the month's with the planned activities in them, so
// when the plan moves stress or social life from the usual value, the engine's «Vanligvis
// 50» sits under that bar (`usual_text`); with no change there is none.
import { useId, useState } from "react";
import type { PlayerView } from "@/shared/api/client";
import { Button } from "@/shared/ui/Button/Button";
import { Icon } from "@/shared/ui/Icon/Icon";
import { Sheet } from "@/shared/ui/Sheet/Sheet";
import styles from "./WellbeingTile.module.css";

/** The sheet's close button (mockup «Skjønner»). */
export const SHEET_OK = "Skjønner";

type WellbeingPart = NonNullable<PlayerView["wellbeing"]>;
type Figure = WellbeingPart["score"];

const PARTS = ["stress", "free_time", "social"] as const;

function Dot({ band }: { band: Figure["band"] }) {
  return <span className={styles.dot} data-band={band} aria-hidden="true" />;
}

export function WellbeingTile({ wellbeing }: { wellbeing: WellbeingPart }) {
  const [infoOpen, setInfoOpen] = useState(false);
  const infoId = useId();
  const { score } = wellbeing;

  return (
    <section className={styles.tile} aria-labelledby="hub-wellbeing">
      <div className={styles.head}>
        <h2 id="hub-wellbeing" className={styles.label}>
          {wellbeing.label}
        </h2>
        <button
          type="button"
          className={styles.info}
          aria-haspopup="dialog"
          aria-label={wellbeing.info_label}
          onClick={() => setInfoOpen(true)}
        >
          <Icon name="info" size="sm" />
        </button>
      </div>
      <p className={styles.score}>
        <span className={styles.value}>
          {score.value}
          <span className={styles.outOf}>/100</span>
        </span>{" "}
        <span className={styles.pill} data-band={score.band}>
          <Dot band={score.band} />
          {score.word}
        </span>
      </p>
      <ul className={styles.bars}>
        {PARTS.map((part) => {
          const figure = wellbeing[part];
          return (
            <li key={part} className={styles.bar}>
              <span>{wellbeing.part_labels[part]}</span>{" "}
              <b className={styles.reading}>
                <Dot band={figure.band} />
                {figure.value} <span className={styles.word}>{figure.word}</span>
              </b>
              <span className={styles.track} aria-hidden="true">
                <span
                  className={styles.fill}
                  data-band={figure.band}
                  style={{ width: `${figure.value}%` }}
                />
              </span>
              {figure.usual_text && <span className={styles.usual}>{figure.usual_text}</span>}
            </li>
          );
        })}
      </ul>
      <p className={styles.foot}>{wellbeing.footer}</p>
      <Sheet
        open={infoOpen}
        onClose={() => setInfoOpen(false)}
        title={wellbeing.info_title}
        describedBy={infoId}
      >
        <p id={infoId}>{wellbeing.info_body}</p>
        <div className={styles.sheetActions}>
          <Button variant="secondary" block onClick={() => setInfoOpen(false)}>
            {SHEET_OK}
          </Button>
        </div>
      </Sheet>
    </section>
  );
}
