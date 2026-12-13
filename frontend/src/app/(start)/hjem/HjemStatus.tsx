"use client";

// The game root on /hjem (AD-17, AD-18). One GET /api/game on entry fills the game store;
// gateFor picks the screen from the latest envelope, and the one focus manager handles
// focus, the title and the announcement when the gate changes. The start and setup gates
// are full-screen; the setup gate shows the step `pending` names: the look
// (surface 06), then the gift (surface 07). Its key holds the step, so going from the look
// to the gift moves focus to the new h1 and announces it. The event gate (surface 12,
// Story 2.5) shows the month's event; its title is the event's title and its key holds
// the event's id. Every scene, the hub's included, gets the view's room (FR-34, Story
// 8.1): this route fills the shared scene's room-layer slots (AD-21). The hub (surface
// 08, Story 2.6) is `Hub`: its key holds the month, so a
// quiet continue moves focus to the new month's h1 and announces it, and a completed life
// changes it too; that change reads the completed text after the heading, so a screen
// reader hears that the life ended. A view without the hub's texts falls back to a plain
// «Hjem» with «Meny». «Fortsett» on a result closes it in the store, which leads to the
// gate behind it. A 401 resets the client
// and goes to /logg-inn?utlogget=1, also when a retry in the background finds the session
// gone. Another refusal shows the server's own message. A refusal that lands on the hub
// (a choice already made in another tab) shows its line there.
//
// Story 3.1: the shell is rendered here. Its tabs (Hjem and Penger) show only when no
// full-screen gate is up: not while loading, and not on the start or a setup step. Under
// the result and event gates and on the hub they show, so the bank stays reachable (an
// event option is paid from the current account). The shell keeps the screen mounted when
// the tabs come in, so focus and the announcement still follow the gate key.
// Story 4.1: the year end (surface 23) is a Hjem gate after the event: its title is its
// heading and its key holds the month. It counts as Hjem, so the tabs show. «Fortsett» and «Ferdig for nå» close it in the page
// session; «Ferdig for nå» also shows the hub's saved line, read after the hub's heading.
//
// Story 5.1: the tabs add Mobil with its count of new messages not opened in this page,
// and from 1100px the right pane shows the inbox (the toast is hidden there). When a gate
// change shows the hub with new messages, the focus manager's one announcement carries
// «Ny melding fra Emma[, og N til].» after any chrome line: nothing else announces it.
// Only in a month this page saw open (the page session's `openedMonth`): on a first load
// or a reload nothing is announced, also when the recap or a year end shown on load
// closes onto the hub; the toast shows unannounced.
//
// Story 4.3: the recap (surface 24) is a full-screen gate right after setup, while the page
// session's `recapDue` is set: no tabs, its title is its heading and its key is `recap`. Its
// button clears `recapDue`, and the gate behind it (result, event, year end or hub) takes
// focus. A view without `year.recap` falls through to the gate behind it, never straight
// to the hub.
//
// Story 9.1: the result gets its «Hvorfor?» from the view's `explain` part, looked up by
// the result's id. Story 9.2: the result and the event gate get their «Tidligere valg»
// note from the same part (`EventScreen` can't import `explain`, so it is passed in here).
//
// Story 7.6: the card warning (surface 20) is the month's event too: with `pending` `event`
// and no `view.event`, the event gate shows `credit`'s warning from `view.credit.card`,
// composed here. Its title is its heading and its key holds the month, so the answer moves
// focus to the hub's h1.
//
// Story 7.7: the crisis step (surface 21) is a Hjem gate before the event while `pending` is
// `crisis_step`: `CrisisStep` from `view.crisis.step`. Its title is the event's title and its
// key holds the month and the step, so each step taken moves focus to the h1 again. Once the
// crisis ends, its end screen is a Hjem gate after the event and before the year end:
// `CrisisEnd` from `view.crisis.ended`, key `crisis-end:<month>`, title its heading.
// «Fortsett» closes it in the page session (`closeCrisisEnd`), and the hub follows. Neither
// fills the screen, so the tabs show and the bank stays reachable.
//
// Story 7.4: the event gate gets family's answers under the option asked about
// (`familyNotesFor`, from `credit`'s part), and a result gets family's line for money taken
// with the card's lines (`cardOutcomesFor`).
//
// Story 4.4: a completed life shows the ending (surface 25), a full-screen gate right after
// the start screens: no tabs, its title is its heading and its key is `ending`, so the
// completing continue moves focus to its h1 and announces the heading. After the ending a
// login lands here. A view without `year.ending` falls back to the completed hub and its
// text, with no tabs (#378): the other tabs send a completed life back here.
//
// Story 4.6: «Spill på nytt» sets the page session's `playAgain`, so gateFor gives the
// start gate over the completed life: its key turns `start`, and focus moves to the
// life-goal screen's h1. Nothing is sent until that screen's confirm, whose start names the
// completed life and replaces it. An `ended` life (ended early from the menu) shows the
// start screens straight away.
//
// Story 2.8: while offline the offline bar shows above the gate, and a failed load shows
// it, with «Prøv igjen», in place of «Laster …» while the load is retried. With no action
// pending the bar offers «Prøv igjen»; a pending action offers it in the gate's chrome line
// once it is still trying. A load the server keeps answering with `internal_error` isn't
// offline (herding 6): after its second attempt the h1 and the transport line, with
// «Prøv igjen», replace «Laster …», so focus has a heading when the button goes.
import Link from "next/link";
import { useRouter } from "next/navigation";
import { useEffect, useRef, useState } from "react";
import { CardWarning } from "@/features/credit/CardWarning";
import { CrisisEnd } from "@/features/credit/CrisisEnd";
import { CrisisStep } from "@/features/credit/CrisisStep";
import { cardOutcomesFor, familyNotesFor } from "@/features/credit/results";
import { disclosuresFor } from "@/features/explain/disclosures";
import { earlierForEvent, earlierForResult, whyForResult } from "@/features/explain/why";
import { AvatarScreen, AVATAR_TITLE } from "@/features/life/AvatarScreen";
import { EventScreen } from "@/features/life/EventScreen";
import { Inbox } from "@/features/phone/Inbox";
import { GiftScreen, GIFT_TITLE } from "@/features/life/GiftScreen";
import { LifeGoalScreen, LIFE_GOAL_TITLE } from "@/features/life/LifeGoalScreen";
import { EndingScreen } from "@/features/year/EndingScreen";
import { RecapScreen } from "@/features/year/RecapScreen";
import { YearEndScreen } from "@/features/year/YearEndScreen";
import { loadGame, onLoggedOut, retryNow, useGame } from "@/shared/api/game";
import { arrivalSentence, LOGGED_OUT_HREF, SAVED_LINE } from "@/shared/api/messages";
import {
  closeCrisisEnd,
  closeRecap,
  closeResult,
  closeYearEnd,
  playAgain,
  tabDots,
  unreadMessages,
} from "@/shared/api/store";
import { FocusManager } from "@/shared/gates/FocusManager";
import {
  FULL_SCREEN_GATES,
  gateFor,
  savedLineShown,
  shownResultOf,
  type Gate,
} from "@/shared/gates/gateFor";
import { AppShell, GAME_TABS } from "@/shared/ui/AppShell/AppShell";
import { ChromeLine } from "@/shared/ui/ChromeLine/ChromeLine";
import { OfflineBar } from "@/shared/ui/OfflineBar/OfflineBar";
import { ResultView } from "@/shared/ui/ResultView/ResultView";
import styles from "./HjemStatus.module.css";
import { Hub } from "./Hub";

// The result, recap, ending and year-end gates' titles are their headings and the event
// gate's the event's title, set below; the setup gate's comes from its step.
const TITLES: Record<
  Exclude<
    Gate,
    "result" | "setup" | "recap" | "ending" | "event" | "yearEnd" | "crisis" | "crisisEnd"
  >,
  string
> = {
  start: LIFE_GOAL_TITLE,
  hub: "Hjem",
};

export function HjemStatus() {
  const router = useRouter();
  const { envelope, session, pendingAction, offline, chrome } = useGame();
  const [failure, setFailure] = useState<string | null>(null);
  const started = useRef(false);

  // A 401 on any game request has reset the client already.
  useEffect(() => onLoggedOut(() => router.replace(LOGGED_OUT_HREF)), [router]);

  useEffect(() => {
    // Once per page, also under React's development double effects.
    if (started.current) return;
    started.current = true;
    void loadGame().then((result) => {
      if (result.kind === "refused" && result.status !== 401) setFailure(result.error.message);
    });
  }, []);

  // «Prøv igjen» in the bar while no action is pending; a pending one has it in its line.
  const bar = offline && <OfflineBar onRetry={pendingAction ? undefined : retryNow} />;

  if (!envelope) {
    if (failure) {
      return (
        <AppShell>
          <div className={styles.view}>
            <h1>Hjem</h1>
            <p>{failure}</p>
          </div>
        </AppShell>
      );
    }
    if (offline) {
      return (
        <AppShell>
          <div className={styles.view}>
            {bar}
            <h1>Hjem</h1>
          </div>
        </AppShell>
      );
    }
    if (chrome) {
      return (
        <AppShell>
          <div className={styles.view}>
            <h1>Hjem</h1>
            <ChromeLine onRetry={retryNow}>{chrome}</ChromeLine>
          </div>
        </AppShell>
      );
    }
    return (
      <AppShell>
        <p className={styles.view}>Laster …</p>
      </AppShell>
    );
  }

  const view = envelope.state;
  let gate = gateFor(envelope, session);
  const recap = gate === "recap" ? (view.year?.recap ?? null) : null;
  // No recap in the view: the gate behind it shows, as if it weren't due.
  if (gate === "recap" && !recap)
    gate = gateFor(envelope, session && { ...session, recapDue: false });
  // A start gate needs the start texts and a setup step its part; the server always sends
  // them with it.
  const avatar = view.pending === "setup_avatar" ? view.avatar : null;
  const gift = view.pending === "setup_gift" ? view.gift : null;
  const monthEvent = view.pending === "event" ? view.event : null;
  const cardWarning =
    view.pending === "event" && !monthEvent ? (view.credit?.card?.warning ?? null) : null;
  if (gate === "start" && !view.start) gate = "hub";
  if (gate === "setup" && !avatar && !gift) gate = "hub";
  if (gate === "event" && !monthEvent && !cardWarning) gate = "hub";
  const crisisStep = gate === "crisis" ? (view.crisis?.step ?? null) : null;
  if (gate === "crisis" && !crisisStep) gate = "hub";
  const crisisEnd = gate === "crisisEnd" ? (view.crisis?.ended ?? null) : null;
  if (gate === "crisisEnd" && !crisisEnd) gate = "hub";
  const ending = gate === "ending" ? (view.year?.ending ?? null) : null;
  if (gate === "ending" && !ending) gate = "hub";
  const yearEnd = gate === "yearEnd" ? (view.year?.end ?? null) : null;
  if (gate === "yearEnd" && !yearEnd) gate = "hub";
  const result = gate === "result" ? shownResultOf(envelope, session) : null;
  let title: string;
  if (result) title = result.heading;
  else if (gate === "setup") title = avatar ? AVATAR_TITLE : GIFT_TITLE;
  else if (gate === "event" && monthEvent) title = monthEvent.title;
  else if (gate === "event" && cardWarning) title = cardWarning.heading;
  else if (crisisStep) title = crisisStep.title;
  else if (crisisEnd) title = crisisEnd.heading;
  else if (recap) title = recap.heading;
  else if (ending) title = ending.heading;
  else if (yearEnd) title = yearEnd.heading;
  else
    title =
      TITLES[
        gate === "result" ||
        gate === "event" ||
        gate === "yearEnd" ||
        gate === "recap" ||
        gate === "ending" ||
        gate === "crisis" ||
        gate === "crisisEnd"
          ? "hub"
          : gate
      ];
  const hubKey = `hub:${view.calendar?.month ?? 0}${view.status === "completed" ? ":completed" : ""}`;
  const gateKey = recap
    ? "recap"
    : ending
      ? "ending"
      : result
        ? `result:${result.id}`
        : gate === "setup"
          ? `setup:${view.pending}`
          : gate === "event" && monthEvent
            ? `event:${monthEvent.event_id}`
            : gate === "event" && cardWarning
              ? `card-warning:${view.calendar?.month ?? 0}`
              : crisisStep
                ? `crisis:${view.calendar?.month ?? 0}:${crisisStep.step}`
                : crisisEnd
                  ? `crisis-end:${crisisEnd.month}`
                  : yearEnd
                    ? `year-end:${view.calendar?.month ?? 0}`
                    : gate === "hub"
                      ? hubKey
                      : gate;

  const state = { pendingAction, offline, chrome };
  // The completed text replaces the CTA without its own heading, so it is read with the
  // hub's when the key turns `:completed`; a refusal line still comes first.
  const completedLine = gate === "hub" && view.status === "completed" ? view.hub?.completed : null;
  const unread = unreadMessages(view, session);
  // Only in a month this page saw open: not after a load, and not on the completed hub,
  // whose key turns `:completed` with no month opening.
  const arrival =
    gate === "hub" &&
    view.hub &&
    view.status !== "completed" &&
    view.calendar &&
    session?.openedMonth === view.calendar.month &&
    unread.length > 0
      ? arrivalSentence(unread[0].sender_name, unread.length - 1)
      : null;
  // A completed life has no tabs: every other tab would send the player back here, also on
  // the hub a view without `year.ending` falls back to (#378).
  const tabs = FULL_SCREEN_GATES.has(gate) || view.status === "completed" ? undefined : GAME_TABS;
  // «Ferdig for nå» on the year end: the hub shows and reads the saved line (Story 4.1).
  const savedLine = gate === "hub" && savedLineShown(envelope, session) ? SAVED_LINE : null;
  const yearMonth = view.calendar?.month ?? 0;
  const line = chrome ?? completedLine ?? savedLine;
  const message = [line, arrival].filter(Boolean).join(" ") || null;
  const pane = tabs && view.phone ? <Inbox phone={view.phone} session={session} inPane /> : null;
  return (
    <AppShell
      tabs={tabs}
      current="Hjem"
      pane={pane}
      badges={{ Mobil: unread.length }}
      dots={tabDots(view)}
    >
      {bar}
      <FocusManager gateKey={gateKey} title={title} message={message}>
        {recap ? (
          <RecapScreen
            view={view}
            recap={recap}
            onContinue={closeRecap}
            disclosures={disclosuresFor(view, session, "recap")}
          />
        ) : ending ? (
          <EndingScreen
            view={view}
            ending={ending}
            onPlayAgain={playAgain}
            disclosures={disclosuresFor(view, session, "ending")}
            chrome={chrome}
          />
        ) : gate === "start" && view.start ? (
          <LifeGoalScreen view={view} start={view.start} {...state} />
        ) : gate === "setup" && avatar ? (
          <AvatarScreen view={view} avatar={avatar} room={view.room} {...state} />
        ) : gate === "setup" && gift ? (
          <GiftScreen view={view} gift={gift} room={view.room} {...state} />
        ) : gate === "event" && monthEvent ? (
          <EventScreen
            view={view}
            event={monthEvent}
            room={view.room}
            earlier={earlierForEvent(view, monthEvent.event_id)}
            notes={familyNotesFor(view, monthEvent.event_id)}
            notesAfter={(now) => familyNotesFor(now, monthEvent.event_id)}
            {...state}
          />
        ) : gate === "event" && cardWarning ? (
          <CardWarning view={view} warning={cardWarning} room={view.room} {...state} />
        ) : crisisStep ? (
          <CrisisStep
            view={view}
            step={crisisStep}
            room={view.room}
            disclosures={disclosuresFor(view, session, "crisis")}
            {...state}
          />
        ) : crisisEnd ? (
          <CrisisEnd
            view={view}
            ended={crisisEnd}
            room={view.room}
            onContinue={() => closeCrisisEnd(crisisEnd.month)}
          />
        ) : result ? (
          <ResultView
            key={result.id}
            result={result}
            calendar={view.calendar}
            look={view.life?.look}
            room={view.room}
            why={whyForResult(view, result.id)}
            earlier={earlierForResult(view, result.id)}
            extraOutcomes={cardOutcomesFor(view, result.id)}
            onContinue={closeResult}
          />
        ) : yearEnd ? (
          <YearEndScreen
            view={view}
            end={yearEnd}
            room={view.room}
            onContinue={() => closeYearEnd(yearMonth, false)}
            onDone={() => closeYearEnd(yearMonth, true)}
          />
        ) : view.hub ? (
          <Hub view={view} hub={view.hub} session={session} saved={savedLine} {...state} />
        ) : (
          <div className={styles.view}>
            <h1 tabIndex={-1}>Hjem</h1>
            {chrome && <p>{chrome}</p>}
            <p>
              <Link href="/meny">Meny</Link>
            </p>
          </div>
        )}
      </FocusManager>
    </AppShell>
  );
}
