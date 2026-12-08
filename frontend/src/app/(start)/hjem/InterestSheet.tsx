"use client";

// The interest sheet (EXPERIENCE «Info button», UX-DR16; DESIGN «Info button»; Story 3.1):
// what interest is, the engine's four-line calculation (balance, × yearly rate, ÷ 12
// months, this month), the pointer to earning more and the BSU rate. Every line comes from
// the engine; the frontend only lays them out, the last as the total. The pointer and the
// BSU line are plain sentences, not links.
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
  return (
    <Sheet open={sheet !== null} onClose={onClose} title={sheet?.title ?? ""}>
      {sheet && (
        <>
          <p>{sheet.intro}</p>
          <ol className={styles.calc}>
            {sheet.lines.map((line, index) => (
              <li
                key={index}
                className={index === sheet.lines.length - 1 ? styles.total : undefined}
              >
                {line}
              </li>
            ))}
          </ol>
          <p>{sheet.pointer}</p>
          <p className={styles.bsu}>{sheet.bsu}</p>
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
