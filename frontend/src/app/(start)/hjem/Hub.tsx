"use client";

// Surface 08, «Hjem» (FR-14, FR-49, UX-DR6, UX-DR9, UX-DR38; mockup V.hjem; Story 2.6).
// A visually hidden h1 («Hjem, januar»), the timeline, the mirror-selfie scene with the
// nickname marker, «Denne måneden» with the engine's sentence, and one CTA. Every text
// comes from the view: the CTA reads «Fortsett til <next month>», or «Se hvordan det gikk»
// in month 60. A tap sends one continue with the view's `plan_version`; while it saves the
// CTA reads «Lagrer …» and keeps focus, then «Prøver fortsatt …» with «Prøv igjen» in the
// chrome line once the game client is still trying (Story 2.8). It reads the pending
// action from the store, so a remount during a save shows the same. Offline, the CTA is
// locked and described by the offline bar. Continue answers with no result: a quiet month
// opens on this hub again (the gate key holds the month, so focus and the announcement
// move), an active month on its event. A completed life has no CTA: the engine's text
// stands in for it until the ending exists (Story 4.4), and «Meny» still works. The CTA
// shows only while nothing is pending: the engine refuses continue then (cannot_continue),
// so a hub reached with a step still open offers no button that always fails. Under
// «Denne måneden» the wellbeing tile shows the view's figures (Story 2.7), full width
// until the bank tile sits beside it (deferred, Story 3.1). Under the sentence come the
// month's chips from the engine (Story 3.1): the interest chip is a button that opens the
// interest sheet. The sheet keeps only the chip's kind and reads its lines from the hub on
// screen, so a newer view (another month, another device) shows its own calculation, and
// the sheet closes when that chip is gone. Story 6.3: the wage chip (money in) and the
// spending chip (money out) come first; the engine's sentence shows only when it sends one
// (a month with no chip, month 1 and month 60), so a month with chips has none (#276).
// Below 768px the CTA is fixed above the
// tab bar; the page keeps 150px clear under the focused control (EXPERIENCE «Focus not
// obscured»). Under the chips «Hva gikk pengene til?» (Story 3.3, `MonthSummary`) opens the
// engine's month summary; it shows only when the summary has a row.
//
// Story 5.1: the phone. The scene has one sticker, a link to /mobil, built here from the
// view's phone rows minus the ones opened in this page: «2 nye» (named «2 nye meldinger»)
// with the coral dot, or «Mobil» with none new (UX-DR40). Below 1100px the message toast
// (surface 09) comes first, while a new message is unopened and the toast hasn't been
// closed this month; × or Esc closes it and moves focus to «Denne måneden». Its sentence
// is announced with the hub's gate change (HjemStatus), never here.
//
// After «Ferdig for nå» on the year end (Story 4.1) a line says everything is saved; the
// gate change reads it after the heading, so it has no live region of its own. The
// timeline's «Året ›» and its month bar lead to /aaret (Story 4.2).
//
// Story 6.3: while a job runs, a second sticker «Jobb 10 t i uka» links to /jobb (UX-DR9,
// EXPERIENCE «Scene»).
//
// Story 6.2: under the sentence, a «Ble ikke noe av» note card for each planned activity
// last month's end dropped (UX-DR15, the plan's `dropped`); the month summary lists the
// evenings that happened («Kveldene i <måned>»).
//
// Story 9.3: the hub's «Forenklet» disclosures (the calendar, the month summary, wellbeing).
// The h1 is hidden, so the (i) sits beside «Denne måneden». The note, one at a time, sits
// right after the month's section, outside it: the region keeps only the month's own
// content, and the timeline, scene, heading and CTA stay in view at 320 px (UX-DR38).
//
// Story 7.5: the crisis check (UX-DR26). When something would start a crisis (the band's
// status isn't `none` or `paid`) the hub repeats the bank's band above the CTA. While the
// view's `continue_warning` isn't `none` the CTA opens the confirm sheet (`ContinueSheet`)
// instead of continuing: «Til banken» goes to /penger, «Fortsett likevel» sends the
// continue. A trigger during a cooldown shows the band but asks nothing. The sheet belongs to
// the month it opened in, so a newer view (the next month, another device) closes it. A due
// crisis month skipped at its opening check has the engine's note under the sentence in
// «Denne måneden».
import { useRouter } from "next/navigation";
import { useRef, useState } from "react";
import { CrisisBand, showsOnHub } from "@/features/credit/CrisisBand";
import { ContinueSheet } from "@/features/credit/ContinueSheet";
import { disclosuresFor } from "@/features/explain/disclosures";
import { WellbeingTile } from "@/features/life/WellbeingTile";
import { Toast } from "@/features/phone/Toast";
import type { PlayerView } from "@/shared/api/client";
import { retryNow, sendAction, type PendingAction } from "@/shared/api/game";
import {
  DROPPED_NOTES_LABEL,
  LOGGED_OUT_HREF,
  MESSAGES_TAB,
  newCountName,
  newCountText,
  SAVING_MESSAGE,
  STILL_TRYING_MESSAGE,
} from "@/shared/api/messages";
import { closeToast, toastOf, unreadMessages, type PageSession } from "@/shared/api/store";
import { Button } from "@/shared/ui/Button/Button";
import { ChromeLine } from "@/shared/ui/ChromeLine/ChromeLine";
import { DisclosureInfo, DisclosureNote, HeadingRow } from "@/shared/ui/Disclosure/Disclosure";
import { GateTop } from "@/shared/ui/GateTop/GateTop";
import { Icon } from "@/shared/ui/Icon/Icon";
import { MoneyChip, type MoneyKey } from "@/shared/ui/MoneyChip/MoneyChip";
import { NoteCards, droppedNotes } from "@/shared/ui/NoteCards/NoteCards";
import { OFFLINE_BAR_ID } from "@/shared/ui/OfflineBar/OfflineBar";
import { Scene, type SceneSticker } from "@/shared/ui/Scene/Scene";
import { Timeline, YEAR_HREF } from "@/shared/ui/Timeline/Timeline";
import styles from "./Hub.module.css";
import { InterestSheet } from "./InterestSheet";
import { MonthSummary } from "./MonthSummary";

/** The month summary's heading (EXPERIENCE word table). */
export const MONTH_HEADING = "Denne måneden";

type HubPart = NonNullable<PlayerView["hub"]>;
type ChipKind = HubPart["chips"][number]["kind"];

/** The phone sticker (UX-DR9, UX-DR40): the count of unopened new messages, or «Mobil». */
export function phoneSticker(unread: number): SceneSticker {
  return {
    href: "/mobil",
    text: unread > 0 ? newCountText(unread) : MESSAGES_TAB,
    label: unread > 0 ? newCountName(unread) : undefined,
    icon: { name: "msg", tone: "cobalt" },
    newDot: unread > 0,
  };
}

/** The job sticker (Story 6.3): the engine's «Jobb 10 t i uka», a link to /jobb. */
export function jobSticker(text: string): SceneSticker {
  return { href: "/jobb", text, icon: { name: "job", tone: "ink" } };
}

/** A hub chip's kind picks only its colour key: the wage is money in, spending money out,
 *  and interest has the round one. */
const CHIP_KEYS: Record<ChipKind, MoneyKey> = { wage: "in", spending: "out", interest: "rate" };

type HubProps = {
  view: PlayerView;
  hub: HubPart;
  pendingAction: PendingAction | null;
  offline: boolean;
  chrome: string | null;
  /** The page session: the phone's opened rows and the toast's closed month. */
  session?: PageSession | null;
  /** The saved line after «Ferdig for nå» on the year end, or null. */
  saved?: string | null;
};

export function Hub({
  view,
  hub,
  pendingAction,
  offline,
  chrome,
  session = null,
  saved = null,
}: HubProps) {
  const router = useRouter();
  const saving = pendingAction !== null;
  const stillTrying = pendingAction?.stillTrying ?? false;
  // The open sheet's chip kind; its lines come from the chip in the current view. When the
  // chip is gone the sheet closes (open=false), and its onClose clears the kind.
  const [sheetKind, setSheetKind] = useState<ChipKind | null>(null);
  const sheet = hub.chips.find((chip) => chip.kind === sheetKind)?.sheet ?? null;
  const monthHeading = useRef<HTMLHeadingElement>(null);
  const stickers = view.phone ? [phoneSticker(unreadMessages(view, session).length)] : [];
  if (view.job?.sticker) stickers.push(jobSticker(view.job.sticker));
  const toast = toastOf(view, session);
  const disclosures = disclosuresFor(view, session, "hub");
  const check = view.crisis?.check ?? null;
  const warning = view.continue_warning !== "none" ? view.continue_warning_text : null;
  // The month the confirm sheet was opened in; it shows only while that month is open and
  // continuing still asks.
  const [confirmMonth, setConfirmMonth] = useState<number | null>(null);
  const month = view.calendar?.month ?? null;
  const confirming = warning !== null && confirmMonth !== null && confirmMonth === month;
  // Continuing stopped asking (the plan changed on another device): the confirm ends, and
  // the open sheet closes through its own close path, so focus goes back to the CTA.
  if (warning === null && confirmMonth !== null) setConfirmMonth(null);

  function onCloseToast() {
    if (view.calendar) closeToast(view.calendar.month);
    monthHeading.current?.focus();
  }

  async function continueMonth() {
    if (saving || offline) return;
    const outcome = await sendAction({ type: "continue", plan_version: view.plan_version }, view);
    if (outcome === "logged-out") router.replace(LOGGED_OUT_HREF);
    // Any answer but a second tap ends the confirm: its message is the hub's chrome line.
    if (outcome !== "busy") setConfirmMonth(null);
  }

  /** The CTA: the confirm sheet first while continuing asks, else the continue. */
  function onContinue() {
    if (saving || offline) return;
    if (warning !== null) {
      setConfirmMonth(month);
      return;
    }
    void continueMonth();
  }

  return (
    <div className={styles.hub}>
      {toast && <Toast row={toast.row} more={toast.more} onClose={onCloseToast} />}
      <GateTop />
      <h1 tabIndex={-1} className={styles.hidden}>
        {hub.heading}
      </h1>
      {view.calendar && <Timeline calendar={view.calendar} yearHref={YEAR_HREF} />}
      <Scene
        art="selfie"
        alt={hub.scene.alt}
        marker={hub.scene.marker}
        look={view.life?.look}
        room={view.room}
        stickers={stickers}
      />
      <section className={styles.month} aria-labelledby="hub-month">
        <HeadingRow>
          <h2 id="hub-month" ref={monthHeading} tabIndex={-1}>
            {MONTH_HEADING}
          </h2>
          <DisclosureInfo disclosures={disclosures} />
        </HeadingRow>
        {hub.summary && <p>{hub.summary}</p>}
        {view.crisis?.skipped && <p>{view.crisis.skipped}</p>}
        <NoteCards notes={droppedNotes(view)} name={DROPPED_NOTES_LABEL} />
        {hub.chips.length > 0 && (
          <div className={styles.chips}>
            {hub.chips.map((chip) => {
              return (
                <MoneyChip
                  key={chip.kind}
                  moneyKey={CHIP_KEYS[chip.kind]}
                  text={chip.text}
                  onInfo={chip.sheet ? () => setSheetKind(chip.kind) : undefined}
                />
              );
            })}
          </div>
        )}
        {/* Keyed by the open month: a new month's summary starts closed. */}
        <MonthSummary key={view.calendar?.month} rows={hub.month_summary} />
      </section>
      <DisclosureNote disclosures={disclosures} className={styles.disclosure} />
      <InterestSheet sheet={sheet} onClose={() => setSheetKind(null)} />
      {view.wellbeing && <WellbeingTile wellbeing={view.wellbeing} />}
      {saved && <p className={styles.saved}>{saved}</p>}
      {(chrome || stillTrying) && (
        <ChromeLine className={styles.chromeGap} onRetry={stillTrying ? retryNow : undefined}>
          {chrome}
        </ChromeLine>
      )}
      {hub.continue_label && view.pending === "none" && showsOnHub(check) && (
        <CrisisBand check={check} className={styles.crisis} />
      )}
      <ContinueSheet
        open={confirming}
        onClose={() => setConfirmMonth(null)}
        title={warning ?? ""}
        sentence={check?.sentence ?? null}
        saving={saving}
        stillTrying={stillTrying}
        offline={offline}
        onContinue={() => void continueMonth()}
        onToBank={() => {
          setConfirmMonth(null);
          router.push("/penger");
        }}
      />
      {hub.continue_label && view.pending === "none" ? (
        <div className={styles.cta}>
          <Button
            variant="cta"
            block
            saving={saving}
            locked={offline}
            aria-describedby={offline ? OFFLINE_BAR_ID : undefined}
            aria-haspopup={warning !== null ? "dialog" : undefined}
            onClick={onContinue}
          >
            {saving ? (
              stillTrying ? (
                STILL_TRYING_MESSAGE
              ) : (
                SAVING_MESSAGE
              )
            ) : (
              <>
                {hub.continue_label}
                <Icon name="arrow" />
              </>
            )}
          </Button>
        </div>
      ) : (
        hub.completed && <p className={styles.completed}>{hub.completed}</p>
      )}
    </div>
  );
}
