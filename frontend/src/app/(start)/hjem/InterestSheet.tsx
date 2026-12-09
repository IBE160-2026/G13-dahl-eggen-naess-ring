"use client";

// The interest sheet (EXPERIENCE «Info button», UX-DR16; DESIGN «Info button»; Story 3.1):
// what interest is, the engine's four-line calculation (balance, × yearly rate, ÷ 12
// months, this month), the pointer to earning more and the BSU rate. Every line comes from
// the engine; the frontend only lays them out, the last as the total. The pointer and the
// BSU line are plain sentences, not links. All four are the sheet's description, read with
// the title when it opens (#323).
import { useId } from "react";
import type { PlayerView } from "@/shared/api/client";
import { Button } from "@/shared/ui/Button/Button";
import { Sheet } from "@/shared/ui/Sheet/Sheet";
import styles from "./InterestSheet.module.css";

/** The sheet's close button (mockup «Skjønner»), as on the wellbeing sheet. */
export const SHEET_OK = "Skjønner";

export type InterestSheetPart = NonNullable<
  NonNullable<PlayerView["hub"]>["chips"][number]["sheet"]
>;

type InterestSheetProps = {
  sheet: InterestSheetPart | null;
  onClose: () => void;
};

export function InterestSheet({ sheet, onClose }: InterestSheetProps) {
  const ids = useId();
  const id = (name: string) => `${ids}-${name}`;
  return (
    <Sheet
      open={sheet !== null}
      onClose={onClose}
      title={sheet?.title ?? ""}
      describedBy={sheet ? ["intro", "calc", "pointer", "bsu"].map(id).join(" ") : undefined}
    >
      {sheet && (
        <>
          <p id={id("intro")}>{sheet.intro}</p>
          <ol id={id("calc")} className={styles.calc}>
            {sheet.lines.map((line, index) => (
              <li
                key={index}
                className={index === sheet.lines.length - 1 ? styles.total : undefined}
              >
                {line}
              </li>
            ))}
          </ol>
          <p id={id("pointer")}>{sheet.pointer}</p>
          <p id={id("bsu")} className={styles.bsu}>
            {sheet.bsu}
          </p>
          <div className={styles.actions}>
            <Button variant="secondary" block onClick={onClose}>
              {SHEET_OK}
            </Button>
          </div>
        </>
      )}
    </Sheet>
  );
}
