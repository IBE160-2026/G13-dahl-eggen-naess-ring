"use client";

// The savings target and «Aktiviteter i år» in the bank (FR-57, FR-55, FR-49, UX-DR23,
// UX-DR37; DESIGN «Progress», «Sheet», «Option radio card», «Month summary»; EXPERIENCE
// «Savings target», «What comes next»; Story 9.5), on /penger after «Hva kommer neste måned»
// and before the life goal. Every text and figure is the view's `explain.savings_target` and
// `explain.activity_spend` (AD-13); the labels here are UI chrome.
//
// The savings target's card: the engine's heading («Sparemål: Billappen») with the
// percentage at its right, the shared progress bar (`shared/ui/Progress`, in tenths of a per
// cent), «Etter planlagte aktiviteter» with the figure before the plan when the plan changes
// it, the rows (the price, the money counted, the planned activities, what is missing), when
// it can be bought, and the note of a target cleared since the last pin. With none pinned it
// shows the engine's line. «Bytt sparemål» («Velg sparemål» with none) opens a sheet with the
// engine's intro and the targets as option radio cards (name, price, when it can be bought);
// «Velg» sends `pin_savings_target`, which moves no money. While it saves the sheet can't be
// closed and «Velg» reads «Lagrer …» (then «Prøver fortsatt …» with «Prøv igjen»); offline
// it is locked, described by the offline bar. When the answer comes the sheet closes, focus
// goes to the card's heading, and a pin announces the new heading. The button is gone while
// the view says `locked` (the setup, or a life that is over).
//
// «Aktiviteter i år» is the shared closed row (`aria-expanded`, focus stays on its button):
// each kind with its spend this year, then «Sum i år» under a full-strength hairline, or the
// engine's one line with none, and the engine's note under them. In January the engine's
// line with last year's whole spend (December included) shows under the row, outside it.
import { useRouter } from "next/navigation";
import { useId, useRef, useState } from "react";
import type { GameAction, PlayerView } from "@/shared/api/client";
import { retryNow, sendAction, type PendingAction } from "@/shared/api/game";
import { LOGGED_OUT_HREF, SAVING_MESSAGE, STILL_TRYING_MESSAGE } from "@/shared/api/messages";
import { getSnapshot } from "@/shared/api/store";
import { Button } from "@/shared/ui/Button/Button";
import { ChromeLine } from "@/shared/ui/ChromeLine/ChromeLine";
import { ClosedRow, closedRowClasses as line } from "@/shared/ui/ClosedRow/ClosedRow";
import { announce } from "@/shared/ui/LiveRegion/announce";
import { OFFLINE_BAR_ID } from "@/shared/ui/OfflineBar/OfflineBar";
import { OptionRadio, OptionRadioGroup } from "@/shared/ui/OptionRadio/OptionRadio";
import { Progress } from "@/shared/ui/Progress/Progress";
import { Sheet } from "@/shared/ui/Sheet/Sheet";
import styles from "./SavingsPanel.module.css";

export const CHANGE_LABEL = "Bytt sparemål";
export const PICK_LABEL = "Velg sparemål";
export const SHEET_TITLE = "Bytt sparemål";
export const CHOOSE_LABEL = "Velg";
export const ACTIVITIES_LABEL = "Aktiviteter i år";
export const TARGET_HEADING_ID = "bank-savings-target";
/** «Velg»'s id: while it saves, it says why the sheet can't be closed. */
const CHOOSE_BUTTON_ID = "savings-target-choose";

type Explain = NonNullable<PlayerView["explain"]>;
type Target = NonNullable<Explain["savings_target"]>;
type Spend = Explain["activity_spend"];
type PinAction = Extract<GameAction, { type: "pin_savings_target" }>;

type SavingsPanelProps = {
  view: PlayerView;
  pendingAction: PendingAction | null;
  offline: boolean;
};

export function SavingsPanel({ view, pendingAction, offline }: SavingsPanelProps) {
  const explain = view.explain;
  if (!explain) return null;
  return (
    <>
      {explain.savings_target && (
        <TargetCard
          view={view}
          target={explain.savings_target}
          pendingAction={pendingAction}
          offline={offline}
        />
      )}
      <ActivitySpend spend={explain.activity_spend} />
    </>
  );
}

type TargetCardProps = SavingsPanelProps & { target: Target };

function TargetCard({ view, target, pendingAction, offline }: TargetCardProps) {
  const router = useRouter();
  const introId = useId();
  const heading = useRef<HTMLHeadingElement>(null);
  const [open, setOpen] = useState(false);
  const [picked, setPicked] = useState<string | null>(null);
  // The sheet closes after the answer: focus then goes to the heading, not the opener.
  const focusHeadingOnClose = useRef(false);
  const sending = pendingAction?.action.type === "pin_savings_target";
  const saving = pendingAction !== null;
  const stillTrying = sending && (pendingAction?.stillTrying ?? false);
  // A pick that left the list (the view refreshed while the sheet was open) falls back.
  const listed = picked !== null && target.choices.some((item) => item.key === picked);
  const choice = (listed ? picked : null) ?? target.target ?? target.choices[0]?.key ?? null;
  // The target pinned now is no change: «Velg» stays locked until another is picked.
  const unchanged = choice !== null && choice === target.target;

  function onClose() {
    setOpen(false);
    if (focusHeadingOnClose.current) {
      focusHeadingOnClose.current = false;
      heading.current?.focus();
    }
  }

  function closeToHeading() {
    focusHeadingOnClose.current = true;
    setOpen(false);
  }

  async function choose() {
    if (saving || offline || choice === null || unchanged) return;
    const action: PinAction = { type: "pin_savings_target", target: choice as PinAction["target"] };
    const outcome = await sendAction(action, view);
    if (outcome === "logged-out") {
      router.replace(LOGGED_OUT_HREF);
      return;
    }
    if (outcome === "busy" || outcome === "offline" || outcome === "aborted") return;
    // Any answer closes the sheet: a refusal's message is the chrome line behind it.
    closeToHeading();
    if (outcome === "sent") {
      const shown = getSnapshot().envelope?.state.explain?.savings_target;
      if (shown) announce(shown.heading);
    }
  }

  return (
    <section className={styles.card} aria-labelledby={TARGET_HEADING_ID}>
      <div className={styles.head}>
        <h2 id={TARGET_HEADING_ID} ref={heading} tabIndex={-1} className={styles.heading}>
          {target.heading}
        </h2>
        {target.percent_text && <b className={styles.percent}>{target.percent_text}</b>}
      </div>
      {target.tenths !== null && target.percent_text && (
        <Progress
          labelledBy={TARGET_HEADING_ID}
          value={target.tenths}
          max={1000}
          valueText={target.percent_text}
        />
      )}
      {target.after_plan && (
        <p className={styles.note}>
          <b className={styles.planMark}>{target.after_plan}</b>
          {target.before_plan && <> {target.before_plan}</>}
        </p>
      )}
      {target.rows.length > 0 && (
        <dl className={styles.rows}>
          {target.rows.map((row) => (
            <div key={row.label} className={styles.row}>
              <dt>{row.label}</dt>
              <dd>{row.amount_text}</dd>
            </div>
          ))}
        </dl>
      )}
      {target.status_text && <p className={styles.note}>{target.status_text}</p>}
      {target.empty && <p className={styles.text}>{target.empty}</p>}
      {target.cleared && <p className={styles.note}>{target.cleared}</p>}
      {!target.locked && target.choices.length > 0 && (
        <div className={styles.actions}>
          <Button
            variant="secondary"
            locked={offline || saving}
            aria-describedby={offline ? OFFLINE_BAR_ID : undefined}
            onClick={() => {
              if (offline || saving) return;
              setPicked(null);
              setOpen(true);
            }}
          >
            {target.target ? CHANGE_LABEL : PICK_LABEL}
          </Button>
        </div>
      )}
      <Sheet
        open={open}
        onClose={onClose}
        title={SHEET_TITLE}
        describedBy={introId}
        lockedBy={sending && !offline ? CHOOSE_BUTTON_ID : undefined}
      >
        <p id={introId} className={styles.intro}>
          {target.sheet_intro}
        </p>
        <OptionRadioGroup legend={SHEET_TITLE} hideLegend>
          {target.choices.map((item) => (
            <OptionRadio
              key={item.key}
              name="savings-target"
              value={item.key}
              checked={choice === item.key}
              title={item.name}
              amount={item.price_text}
              meaning={item.status_text}
              locked={sending}
              describedBy={sending ? CHOOSE_BUTTON_ID : undefined}
              onSelect={setPicked}
            />
          ))}
        </OptionRadioGroup>
        <div className={styles.sheetActions}>
          <Button
            id={CHOOSE_BUTTON_ID}
            variant="primary"
            block
            saving={sending}
            locked={offline || choice === null || (!sending && (saving || unchanged))}
            aria-describedby={offline ? OFFLINE_BAR_ID : undefined}
            onClick={() => void choose()}
          >
            {sending ? (stillTrying ? STILL_TRYING_MESSAGE : SAVING_MESSAGE) : CHOOSE_LABEL}
          </Button>
        </div>
        {stillTrying && <ChromeLine className={styles.chromeGap} onRetry={retryNow} />}
      </Sheet>
    </section>
  );
}

function ActivitySpend({ spend }: { spend: Spend }) {
  return (
    <>
      <ClosedRow label={ACTIVITIES_LABEL}>
        {spend.empty !== null ? (
          <p className={line.text}>{spend.empty}</p>
        ) : (
          <ul className={line.list}>
            {spend.rows.map((row) => (
              <li key={row.kind} className={line.item}>
                <div className={line.line}>
                  <span className={line.key} data-key="out" aria-hidden="true" />
                  <span className={line.title}>{row.name}</span>
                  <span className={line.amount}>{row.amount_text}</span>
                </div>
              </li>
            ))}
            {spend.total_text !== null && (
              <li className={`${line.item} ${line.total}`}>
                <div className={line.line}>
                  <span className={line.key} data-key="none" aria-hidden="true" />
                  <span className={line.title}>{spend.total_label}</span>
                  <span className={line.amount}>{spend.total_text}</span>
                </div>
              </li>
            )}
          </ul>
        )}
        <p className={styles.spendNote}>{spend.note}</p>
      </ClosedRow>
      {/* In January, last year's whole spend (December included), the engine's line. */}
      {spend.last_year !== null && <p className={styles.lastYear}>{spend.last_year}</p>}
    </>
  );
}
