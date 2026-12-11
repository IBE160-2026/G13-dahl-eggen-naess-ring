"use client";

// Surface 15, the month plan (FR-45, FR-52, FR-53, UX-DR14; DESIGN «Slot row», «Sheet»,
// Layout «The plan»; EXPERIENCE «Add list», «Same as last month», «No free evening», «No
// job»; mockup `#plan`; Story 6.1). From the top: a round back link to Hjem below 768px,
// the h1 («Kveldene i april») and the summary («3 frie kvelder · 1 planlagt»). Then one row
// per free evening: a filled one is a white card with «Kveld n», the activity, its cost and
// effect, and a round ×; an empty one reads «Tom» with a dashed border. Under the evenings
// the quiet locked line for what school and work take, «Samme kvelder som i <måned>» while
// last month's activities can be placed again, what the last repeat couldn't place, and the
// total («Aktivitetene koster»).
//
// The add list: Fritid | Jobb as two toggle buttons (`aria-pressed`) that filter it. Fritid
// lists the activities the player can place now with cost and effect: a placed one shows a
// check, and a locked one says why (the engine's reason: the turn, «Alle de frie kveldene er
// fylt opp. …», or «Mangler 249 kr»). Jobb says there is no job yet, or no shifts this month,
// until one-off shifts come (Story 6.7). Below 1100px an empty evening's «+ Legg til» opens
// the list in a sheet titled with the evening, and + places the activity on that evening.
// From 1100px the list is always beside the evenings, an empty evening reads «Velg i lista →»
// (not a control), and + places on the first free evening. Which one shows is CSS only.
//
// Every change is an action with the Saving state, locked offline, sent with the plan's
// version (a stale one is `plan_changed`, whose refusal brings the current plan, shown
// with the other-device line). On success it is announced;
// focus goes to the filled evening after a place, to the evening's «Legg til» after a
// remove (or the list's heading from 1100px, where that button is hidden), and to the first
// evening after a repeat. A refusal is the chrome line. Every figure and game text comes
// from the view (AD-13); the labels here are UI chrome.
//
// Story 6.2: an evening that continue would drop as things stand carries the engine's
// warning under its cost («Blir ikke noe av: mangler 78 kr.», on the warn tint), and an
// invitation activity in the list says who invited the player («Invitasjon fra Emma»). The
// sheet is open only while its evening is empty, so a newer view that filled it closes it.
//
// Story 9.3: «Forenklet» D26 (the evenings) as a note under the summary the first time, then
// behind the (i) beside the h1 (`disclosuresFor`, `DisclosureNote`, `DisclosureInfo`).
//
// Story 6.7 (FR-47, FR-52): the Jobb filter lists this month's one-off shifts (the engine's
// `plan.shifts`), each with its name, «6,5 t · +906 kr lønn i januar» and «+ Legg til»
// (`place_shift`), the check once placed, or the engine's lock; with none it says there is
// no job yet, or no shifts this month. A shift's evening is filled like an activity's (its
// name, hours and pay) with the round × (`remove_activity`). /plan#jobb (from /jobb's «Til
// planen») opens with Jobb pressed.
import Link from "next/link";
import { useRouter } from "next/navigation";
import { useEffect, useRef, useState, useSyncExternalStore } from "react";
import { disclosuresFor } from "@/features/explain/disclosures";
import type { GameAction, PlayerView } from "@/shared/api/client";
import { retryNow, sendAction, type PendingAction } from "@/shared/api/game";
import {
  ADD_LABEL,
  ADD_LIST_HEADING,
  LEISURE_FILTER,
  LOGGED_OUT_HREF,
  NO_JOB_YET,
  NO_SHIFTS,
  NOT_PLACED_LABEL,
  PICK_IN_LIST,
  PLACED_LABEL,
  SAVING_MESSAGE,
  STILL_TRYING_MESSAGE,
  WORK_FILTER,
  activityPlacedMessage,
  eveningEmptyMessage,
  removeLabel,
  repeatedMessage,
} from "@/shared/api/messages";
import { getSnapshot, type PageSession } from "@/shared/api/store";
import { Button } from "@/shared/ui/Button/Button";
import { ChromeLine } from "@/shared/ui/ChromeLine/ChromeLine";
import { DisclosureInfo, DisclosureNote, HeadingRow } from "@/shared/ui/Disclosure/Disclosure";
import { Icon } from "@/shared/ui/Icon/Icon";
import { announce } from "@/shared/ui/LiveRegion/announce";
import { LockedButton } from "@/shared/ui/LockedButton/LockedButton";
import { OFFLINE_BAR_ID } from "@/shared/ui/OfflineBar/OfflineBar";
import { Sheet } from "@/shared/ui/Sheet/Sheet";
import styles from "./Plan.module.css";

export const BACK_LABEL = "Tilbake til Hjem";
/** The group of the two filters, read before them. */
export const FILTER_GROUP_LABEL = "Vis";
/** The evenings' list, named for screen readers. */
export const EVENINGS_LABEL = "Kveldene";

type PlanPart = NonNullable<PlayerView["plan"]>;
type ActivityView = PlanPart["activities"][number];
type ShiftView = PlanPart["shifts"][number];
/** What the add list places: an activity or a one-off shift (Story 6.7). */
type Placeable = { kind: "activity"; id: string } | { kind: "shift"; id: string };
type Filter = "leisure" | "work";

function subscribeToHash(changed: () => void): () => void {
  window.addEventListener("hashchange", changed);
  return () => window.removeEventListener("hashchange", changed);
}
const readHash = () => window.location.hash;
const noHash = () => "";

/** The id of the turn lock's line, which every locked control points at. */
const LOCK_ID = "plan-lock";

type PlanProps = {
  view: PlayerView;
  plan: PlanPart;
  pendingAction: PendingAction | null;
  offline: boolean;
  chrome: string | null;
  /** The page session: the «Forenklet» disclosures marked as seen in this page (Story 9.3). */
  session?: PageSession | null;
};

/** Whether an element is shown: false for one CSS hides at this width. Where the browser
 *  can't tell (jsdom), it is taken as shown. */
function isShown(element: HTMLElement): boolean {
  return typeof element.checkVisibility === "function" ? element.checkVisibility() : true;
}

/** The plan in the store after an action, for the announcement. */
function latestPlan(): PlanPart | null {
  return getSnapshot().envelope?.state.plan ?? null;
}

export function Plan({ view, plan, pendingAction, offline, chrome, session = null }: PlanProps) {
  const router = useRouter();
  const root = useRef<HTMLDivElement>(null);
  const listHeading = useRef<HTMLHeadingElement>(null);
  const focusNext = useRef<(() => boolean) | null>(null);
  // /plan#jobb (from /jobb's «Til planen», Story 6.7) opens with the Jobb filter pressed
  // until the player picks one. The hash is read as an external store: after a client
  // navigation the router writes the new URL in the commit, after this first render, and
  // React reads the hash again then.
  const hash = useSyncExternalStore(subscribeToHash, readHash, noHash);
  const [chosen, setFilter] = useState<Filter | null>(null);
  const filter: Filter = chosen ?? (hash === "#jobb" ? "work" : "leisure");
  const [sheetSlot, setSheetSlot] = useState<number | null>(null);
  // Bumped when a focus target is set: the new view may already be on screen by then.
  const [focusTick, setFocusTick] = useState(0);
  const saving = pendingAction !== null;
  const stillTrying = pendingAction?.stillTrying ?? false;
  const pending = pendingAction?.action;
  const turnLock = plan.locked_reason;
  // The sheet is open only while its evening is empty: a newer view that filled it (another
  // device, or the place itself) closes it (PR #379).
  const sheetEvening =
    plan.evenings.find(
      (evening) => evening.slot === sheetSlot && !evening.activity && !evening.shift,
    ) ?? null;

  // Focus after a change, once the new view (and the sheet's close, a child's effect that
  // runs first) is on screen. It waits until its target is there.
  useEffect(() => {
    if (focusNext.current?.()) focusNext.current = null;
  }, [focusTick, view, sheetSlot]);

  function focusWhenShown(target: () => boolean) {
    focusNext.current = target;
    setFocusTick((tick) => tick + 1);
  }

  function eveningRow(selector: string): HTMLElement | null {
    return root.current?.querySelector<HTMLElement>(selector) ?? null;
  }

  async function send(action: GameAction): Promise<boolean> {
    focusNext.current = null;
    const outcome = await sendAction(action, view);
    if (outcome === "logged-out") {
      router.replace(LOGGED_OUT_HREF);
      return false;
    }
    // A refusal is the chrome line on the page, so the sheet gives way to it.
    if (outcome !== "busy" && outcome !== "offline") setSheetSlot(null);
    return outcome === "sent";
  }

  async function place(item: Placeable, slot: number | null) {
    if (saving || offline || turnLock) return;
    const action: GameAction =
      item.kind === "shift"
        ? { type: "place_shift", shift: item.id, slot, plan_version: view.plan_version }
        : { type: "place_activity", activity: item.id, slot, plan_version: view.plan_version };
    const sent = await send(action);
    if (!sent) return;
    const filled = (e: PlanPart["evenings"][number]) =>
      item.kind === "shift" ? e.shift === item.id : e.activity === item.id;
    const evening = latestPlan()?.evenings.find(filled);
    if (evening) announce(activityPlacedMessage(evening.title, evening.label));
    focusWhenShown(() => {
      const row = eveningRow(`[data-${item.kind}="${item.id}"]`);
      row?.focus();
      return row !== null;
    });
  }

  async function remove(slot: number, label: string) {
    if (saving || offline || turnLock) return;
    const sent = await send({ type: "remove_activity", slot, plan_version: view.plan_version });
    if (!sent) return;
    announce(eveningEmptyMessage(label));
    focusWhenShown(() => {
      const add = eveningRow(`[data-add-slot="${slot}"]`);
      if (add === null) return false;
      if (isShown(add)) add.focus();
      else listHeading.current?.focus();
      return true;
    });
  }

  async function repeat() {
    if (saving || offline || turnLock) return;
    const sent = await send({ type: "repeat_plan", plan_version: view.plan_version });
    if (!sent) return;
    const next = latestPlan();
    if (next) {
      const filled = (p: PlanPart) => p.evenings.filter((e) => e.activity || e.shift).length;
      announce(
        repeatedMessage(
          next.summary,
          filled(next) - filled(plan),
          next.not_placed.length,
          next.free,
        ),
      );
    }
    focusWhenShown(() => {
      const first = eveningRow("[data-slot]");
      first?.focus();
      return first !== null;
    });
  }

  const repeating = pending?.type === "repeat_plan";
  const disclosures = disclosuresFor(view, session, "plan");

  return (
    <div className={styles.plan} ref={root}>
      <div className={styles.head}>
        <Link href="/hjem" className={styles.back} aria-label={BACK_LABEL}>
          <Icon name="back" />
        </Link>
        <HeadingRow>
          <h1 tabIndex={-1}>{plan.title}</h1>
          <DisclosureInfo disclosures={disclosures} />
        </HeadingRow>
      </div>
      <p className={styles.summary}>{plan.summary}</p>
      <DisclosureNote disclosures={disclosures} />

      {(chrome || stillTrying) && (
        <ChromeLine onRetry={stillTrying ? retryNow : undefined}>{chrome}</ChromeLine>
      )}
      {turnLock && (
        <p id={LOCK_ID} className={styles.lock}>
          {turnLock}
        </p>
      )}

      <div className={styles.columns}>
        <div className={styles.evenings}>
          <ul className={styles.slots} aria-label={EVENINGS_LABEL}>
            {plan.evenings.map((evening) => {
              if (evening.activity || evening.shift) {
                const removing =
                  pending?.type === "remove_activity" && pending.slot === evening.slot;
                return (
                  <li
                    key={evening.slot}
                    className={`${styles.slot} ${styles.filled}`}
                    tabIndex={-1}
                    data-slot={evening.slot}
                    data-activity={evening.activity ?? undefined}
                    data-shift={evening.shift ?? undefined}
                  >
                    <span className={styles.label}>{evening.label}</span>
                    <span className={styles.slotText}>
                      <span className={styles.slotTitle}>{evening.title}</span>
                      {evening.meta && <span className={styles.meta}>{evening.meta}</span>}
                      {evening.warning && <span className={styles.warning}>{evening.warning}</span>}
                    </span>
                    <Button
                      variant="secondary"
                      className={styles.remove}
                      aria-label={
                        removing
                          ? stillTrying
                            ? STILL_TRYING_MESSAGE
                            : SAVING_MESSAGE
                          : removeLabel(evening.title, evening.label)
                      }
                      saving={removing}
                      locked={Boolean(turnLock) || offline || (saving && !removing)}
                      aria-describedby={turnLock ? LOCK_ID : offline ? OFFLINE_BAR_ID : undefined}
                      onClick={() => void remove(evening.slot, evening.label)}
                    >
                      <Icon name="x" size="sm" />
                    </Button>
                  </li>
                );
              }
              return (
                <li
                  key={evening.slot}
                  className={`${styles.slot} ${styles.empty}`}
                  tabIndex={-1}
                  data-slot={evening.slot}
                >
                  <span className={styles.label}>{evening.label}</span>
                  <span className={styles.slotText}>
                    <span className={styles.emptyTitle}>{evening.title}</span>
                  </span>
                  <Button
                    variant="cta"
                    className={styles.add}
                    data-add-slot={evening.slot}
                    aria-label={`${ADD_LABEL}, ${evening.label}`}
                    locked={Boolean(turnLock)}
                    aria-describedby={turnLock ? LOCK_ID : undefined}
                    onClick={() => {
                      if (!turnLock) setSheetSlot(evening.slot);
                    }}
                  >
                    <Icon name="plus" size="sm" />
                    {ADD_LABEL}
                  </Button>
                  <span className={styles.hint}>{PICK_IN_LIST}</span>
                </li>
              );
            })}
            {plan.locked_line && (
              <li className={styles.lockedLine}>
                <Icon name="lock" size="sm" />
                {plan.locked_line}
              </li>
            )}
          </ul>

          {plan.repeat_text &&
            (turnLock ? (
              <LockedButton reason={turnLock}>{plan.repeat_text}</LockedButton>
            ) : (
              <Button
                variant="secondary"
                saving={repeating}
                locked={offline || (saving && !repeating)}
                aria-describedby={offline ? OFFLINE_BAR_ID : undefined}
                onClick={() => void repeat()}
              >
                {repeating
                  ? stillTrying
                    ? STILL_TRYING_MESSAGE
                    : SAVING_MESSAGE
                  : plan.repeat_text}
              </Button>
            ))}

          {plan.not_placed.length > 0 && (
            <ul className={styles.notPlaced} aria-label={NOT_PLACED_LABEL}>
              {plan.not_placed.map((item) => (
                <li key={item.activity}>
                  <strong>{item.title}</strong> {item.text}
                </li>
              ))}
            </ul>
          )}

          <p className={styles.total}>
            <span>{plan.total_label}</span>
            <strong>{plan.total_text}</strong>
          </p>
        </div>

        <section className={styles.side} aria-labelledby="plan-add">
          <h2 id="plan-add" ref={listHeading} tabIndex={-1} className={styles.sideHeading}>
            {ADD_LIST_HEADING}
          </h2>
          <AddList
            idPrefix="plan-side"
            view={view}
            plan={plan}
            filter={filter}
            onFilter={setFilter}
            pendingAction={pendingAction}
            offline={offline}
            onPlace={(item) => void place(item, null)}
          />
        </section>
      </div>

      <Sheet
        open={sheetEvening !== null}
        onClose={() => setSheetSlot(null)}
        title={sheetEvening?.label ?? ""}
        lockedBy={
          offline
            ? undefined
            : pending?.type === "place_activity"
              ? `plan-sheet-add-${pending.activity}`
              : pending?.type === "place_shift"
                ? `plan-sheet-shift-add-${pending.shift}`
                : undefined
        }
      >
        {sheetEvening && (
          <AddList
            idPrefix="plan-sheet"
            view={view}
            plan={plan}
            filter={filter}
            onFilter={setFilter}
            pendingAction={pendingAction}
            offline={offline}
            onPlace={(item) => void place(item, sheetEvening.slot)}
          />
        )}
      </Sheet>
    </div>
  );
}

type AddListProps = {
  idPrefix: string;
  view: PlayerView;
  plan: PlanPart;
  filter: Filter;
  onFilter: (filter: Filter) => void;
  pendingAction: PendingAction | null;
  offline: boolean;
  onPlace: (item: Placeable) => void;
};

/** The add list (EXPERIENCE «Add list»): the two filters, then the activities, or this
 *  month's one-off shifts or the Jobb line. The same list beside the evenings and in the
 *  sheet. */
function AddList({
  idPrefix,
  view,
  plan,
  filter,
  onFilter,
  pendingAction,
  offline,
  onPlace,
}: AddListProps) {
  return (
    <div className={styles.addList}>
      <div className={styles.filters} role="group" aria-label={FILTER_GROUP_LABEL}>
        <button
          type="button"
          className={styles.filter}
          aria-pressed={filter === "leisure"}
          onClick={() => onFilter("leisure")}
        >
          {LEISURE_FILTER}
        </button>
        <button
          type="button"
          className={styles.filter}
          aria-pressed={filter === "work"}
          onClick={() => onFilter("work")}
        >
          {WORK_FILTER}
        </button>
      </div>
      {filter === "leisure" ? (
        <ul className={styles.activities}>
          {plan.activities.map((activity) => (
            <ActivityRow
              key={activity.id}
              idPrefix={idPrefix}
              activity={activity}
              pendingAction={pendingAction}
              offline={offline}
              onPlace={onPlace}
            />
          ))}
        </ul>
      ) : plan.shifts.length > 0 ? (
        <ul className={styles.activities}>
          {plan.shifts.map((shift) => (
            <ActivityRow
              key={shift.id}
              idPrefix={`${idPrefix}-shift`}
              activity={shift}
              kind="shift"
              pendingAction={pendingAction}
              offline={offline}
              onPlace={onPlace}
            />
          ))}
        </ul>
      ) : (
        <p className={styles.none}>{view.job?.current ? NO_SHIFTS : NO_JOB_YET}</p>
      )}
    </div>
  );
}

type ActivityRowProps = {
  idPrefix: string;
  /** An activity, or a one-off shift (`kind` "shift", Story 6.7), which has no kind,
   *  description or invitation. */
  activity: ActivityView | ShiftView;
  kind?: Placeable["kind"];
  pendingAction: PendingAction | null;
  offline: boolean;
  onPlace: (item: Placeable) => void;
};

function ActivityRow({
  idPrefix,
  activity,
  kind = "activity",
  pendingAction,
  offline,
  onPlace,
}: ActivityRowProps) {
  const titleId = `${idPrefix}-${activity.id}`;
  const saving = pendingAction !== null;
  const stillTrying = pendingAction?.stillTrying ?? false;
  const pending = pendingAction?.action;
  const placing =
    kind === "shift"
      ? pending?.type === "place_shift" && pending.shift === activity.id
      : pending?.type === "place_activity" && pending.activity === activity.id;
  const invitation = "invitation" in activity ? activity.invitation : null;
  const description = "description" in activity ? activity.description : null;
  let control;
  if (activity.placed) {
    control = (
      <span className={styles.placed}>
        <Icon name="check" size="sm" />
        {PLACED_LABEL}
      </span>
    );
  } else if (activity.locked_reason) {
    control = (
      <LockedButton reason={activity.locked_reason} describedBy={titleId}>
        {ADD_LABEL}
      </LockedButton>
    );
  } else {
    control = (
      <Button
        id={`${idPrefix}-add-${activity.id}`}
        variant="secondary"
        saving={placing}
        locked={offline || (saving && !placing)}
        aria-describedby={offline ? `${titleId} ${OFFLINE_BAR_ID}` : titleId}
        onClick={() => onPlace({ kind, id: activity.id })}
      >
        {placing ? (
          stillTrying ? (
            STILL_TRYING_MESSAGE
          ) : (
            SAVING_MESSAGE
          )
        ) : (
          <>
            <Icon name="plus" size="sm" />
            {ADD_LABEL}
          </>
        )}
      </Button>
    );
  }
  return (
    <li className={styles.activity}>
      <div className={styles.activityText}>
        <h3 id={titleId} className={styles.activityTitle}>
          {activity.title}
        </h3>
        {invitation && <p className={styles.invitation}>{invitation}</p>}
        <p className={styles.meta}>{activity.meta}</p>
        {description && <p className={styles.description}>{description}</p>}
      </div>
      <div className={styles.activityControl}>{control}</div>
    </li>
  );
}
