"use client";

// /mobil and /mobil/[id], the phone's routes (surfaces 10 and 11, AD-17, AD-18; Story
// 5.1). One GET /api/game on entry fills the game store, as on /hjem and /penger. Under a
// full-screen gate (the start, a setup step or the recap, Story 4.3) the phone isn't
// reachable, so the player is sent to /hjem, like the bank; under the event and result gates and on the hub it shows
// with the tabs. While loading there are no tabs. The routes work the same at every width:
// the thread opens in the centre column, and there is no pane beside them (opening area
// routes in the pane is deferred, as for the bank). The one focus manager gives each
// screen its title and focus on its h1: «Meldinger», the sender's name with the month
// («Mamma, mars», so two threads from one sender differ), or the not-found heading. Its
// key holds the open month, so a newer view that opens another month while the phone is
// on screen counts as a screen change. A 401 resets the client and goes to /logg-inn?utlogget=1. Offline, the offline
// bar shows above the phone; reading needs no network once the view is here. Story 5.4: an
// offer's thread sends `take_option` from its open option, locked offline and while an
// action saves.
//
// Story 6.3: a thread for a job offer (`row.option.option` a job) shows, in place of the
// option card, the job view's offer for that
// option under the bubble, with «Ta jobben» (`JobOffer`); a job already held reads «Du har
// tatt denne jobben.», another job held «Du har allerede en jobb.», and an offer that isn't
// open now «Tilbudet er ikke åpent nå.».
// After a take the card gives way to that line, so focus moves to it (the button is gone).
//
// Story 6.4: the summer job's offer (M-022) is answered the same way, but only by the offer
// for the July after the month it arrived in: a message from an earlier year reads «Tilbudet
// er ikke åpent nå.», even when this year's offer is open. A summer job taken for that July
// reads «Du har tatt sommerjobben.» followed by the summer card's status (its start, its
// payment, or the cut or cancel note), and a job held doesn't block it. With the cap full the
// card shows locked with the engine's reason.
//
// Story 6.6: an employer offer's thread (`row.kind` `offer` with no option: the answer to an
// hours request or the extra shifts) shows the job view's card for it, found in
// `job.employer_offers` by the row's key (`message_key`), with «Ja takk» / «Nei takk» while
// it is open and its status line after (answered, expired, or a no's reason).
//
// Story 6.2: an invitation's thread (`row.kind` `invitation`) is answered by its activity,
// found in the plan's list by `row.activity` while the invitation's month is open
// (`InvitationAnswer`): «Legg i planen» places it on the first free evening, «Nei takk» goes
// back to the inbox and sends nothing, «Lagt i planen.» once it is placed, and «Invitasjonen
// gjaldt bare i <måned>.» after its month.
//
// Story 7.1: the card's offer (M-070, `row.option.option` `credit_card`) is answered by
// `credit`'s card offer, with the payment choice and «Ta kortet»; once a card is held it
// reads «Du har kredittkort.», and before 18 «Tilbudet er ikke åpent nå.».
//
// Story 8.4: the gift moped's offer (M-081, a drawn offer: `row.drawn_offer` `gift_moped`,
// no open option) is answered by `belongings`' gift card (`GiftMopedOffer`) with «Ta imot»,
// then the engine's line once it is taken, after its month or with a moped owned; with no
// gift in the view it reads «Tilbudet er ikke åpent nå.».
import { useRouter } from "next/navigation";
import { useEffect, useRef, useState } from "react";
import { GiftMopedOffer } from "@/features/belongings/GiftMopedOffer";
import { CardOffer } from "@/features/credit/CardOffer";
import { Inbox } from "@/features/phone/Inbox";
import { Thread } from "@/features/phone/Thread";
import { InvitationAnswer } from "@/features/work/InvitationAnswer";
import { JobOffer } from "@/features/work/JobOffer";
import { WorkOfferCard } from "@/features/work/WorkOfferCard";
import type { PlayerView } from "@/shared/api/client";
import { loadGame, onLoggedOut, retryNow, useGame } from "@/shared/api/game";
import { LOGGED_OUT_HREF, MESSAGE_NOT_FOUND_TITLE, MESSAGES_TITLE } from "@/shared/api/messages";
import { tabDots, unreadMessages } from "@/shared/api/store";
import { FocusManager } from "@/shared/gates/FocusManager";
import { FULL_SCREEN_GATES, gateFor } from "@/shared/gates/gateFor";
import { AppShell, GAME_TABS } from "@/shared/ui/AppShell/AppShell";
import { OfflineBar } from "@/shared/ui/OfflineBar/OfflineBar";
import styles from "./PhoneStatus.module.css";

/** Where the phone sends the player under a full-screen gate. */
export const HJEM_HREF = "/hjem";
/** Under an offer whose option isn't open now (Story 6.3). */
export const OFFER_CLOSED = "Tilbudet er ikke åpent nå.";
/** Under the offer of the job the player holds (Story 6.3). */
export const OFFER_TAKEN = "Du har tatt denne jobben.";
/** Under an offer the player can't take beside the other job they hold (Story 6.3). */
export const OFFER_HELD = "Du har allerede en jobb.";
/** Under the summer job's offer once it is taken for that July (Story 6.4). */
export const OFFER_SUMMER_TAKEN = "Du har tatt sommerjobben.";
/** Under the card's offer once a card is held (Story 7.1). */
export const OFFER_CARD_TAKEN = "Du har kredittkort.";
const CREDIT_CARD = "credit_card";
const GIFT_MOPED = "gift_moped";

type Row = NonNullable<PlayerView["phone"]>["rows"][number];
type JobOption = NonNullable<PlayerView["job"]>["offers"][number]["option"];

/** The offers this route answers: the jobs (Story 6.3) and the summer job (Story 6.4).
 * Other offers come with their epics. */
const JOB_OPTIONS: ReadonlySet<string> = new Set<JobOption>([
  "part_time_job",
  "part_time_job_after_school",
  "full_time_job",
  "summer_job",
]);
const SUMMER_JOB: JobOption = "summer_job";

type PhoneStatusProps = {
  /** The row key of /mobil/[id]; left out on /mobil. */
  messageKey?: string;
};

export function PhoneStatus({ messageKey }: PhoneStatusProps) {
  const router = useRouter();
  const { envelope, session, pendingAction, offline, chrome } = useGame();
  const answerLine = useRef<HTMLParagraphElement>(null);

  /** What answers a job offer's thread: its offer card, or a line saying why not; an
   *  invitation's: its activity from the plan's list (Story 6.2); the card offer's (Story
   *  7.1); and the gift moped's: its gift card (Story 8.4). */
  function answerFor(view: PlayerView, row: Row | null) {
    if (row?.kind === "invitation" && row.activity) {
      const current = row.month === view.calendar?.month;
      const activity = current
        ? (view.plan?.activities.find((a) => a.id === row.activity) ?? null)
        : null;
      return (
        <InvitationAnswer
          ref={answerLine}
          view={view}
          activity={activity}
          monthName={row.month_name}
          current={current}
          pendingAction={pendingAction}
          offline={offline}
          onPlaced={() => answerLine.current?.focus()}
        />
      );
    }
    if (row?.drawn_offer === GIFT_MOPED) {
      // Story 8.4: the gift card from `belongings`, or a line when the view has none.
      const gift = view.belongings?.gift;
      if (gift) {
        return (
          <GiftMopedOffer view={view} gift={gift} pendingAction={pendingAction} offline={offline} />
        );
      }
      return (
        <p ref={answerLine} tabIndex={-1}>
          {OFFER_CLOSED}
        </p>
      );
    }
    if (row?.kind === "offer" && !row.option && view.job) {
      const work = view.job.employer_offers.find((o) => o.message_key === row.key);
      if (work) {
        return (
          <WorkOfferCard
            view={view}
            offer={work}
            pendingAction={pendingAction}
            offline={offline}
            headingId="thread-work-offer"
          />
        );
      }
    }
    const option = row?.option?.option;
    if (row && option === CREDIT_CARD && view.credit) {
      // Story 7.1: the card's offer, or a line once the card is taken.
      const offer = view.credit.offer;
      if (offer) {
        return (
          <CardOffer
            view={view}
            offer={offer}
            pendingAction={pendingAction}
            offline={offline}
            headingId="thread-offer-credit_card"
            onTaken={() => answerLine.current?.focus()}
          />
        );
      }
      return (
        <p ref={answerLine} tabIndex={-1}>
          {view.credit.card ? OFFER_CARD_TAKEN : OFFER_CLOSED}
        </p>
      );
    }
    if (!row || !option || !JOB_OPTIONS.has(option) || !view.job) return undefined;
    const summer = option === SUMMER_JOB;
    // A summer offer answers only in the month it arrived: it is for the July after.
    const current = !summer || row.month === view.calendar?.month;
    const offer = current ? view.job.offers.find((o) => o.option === option) : undefined;
    if (offer) {
      return (
        <JobOffer
          view={view}
          offer={offer}
          pendingAction={pendingAction}
          offline={offline}
          headingId={`thread-offer-${offer.option}`}
          onTaken={() => answerLine.current?.focus()}
        />
      );
    }
    const taken = summer && view.job.summer?.month === row.month + 1 ? view.job.summer : null;
    if (taken) {
      // The summer card's status follows: «Starter i juli», «Betalt i juli.», or why July cut
      // or cancelled it, as /jobb and Hjem say.
      return (
        <>
          <p ref={answerLine} tabIndex={-1}>
            {OFFER_SUMMER_TAKEN}
          </p>
          <p>{taken.status_text}</p>
        </>
      );
    }
    const job = view.job.current;
    const held = job && !job.ends_text ? job.option : null;
    const line = summer
      ? OFFER_CLOSED
      : held === option
        ? OFFER_TAKEN
        : held
          ? OFFER_HELD
          : OFFER_CLOSED;
    return (
      <p ref={answerLine} tabIndex={-1}>
        {line}
      </p>
    );
  }
  const [failure, setFailure] = useState<string | null>(null);
  const started = useRef(false);

  useEffect(() => onLoggedOut(() => router.replace(LOGGED_OUT_HREF)), [router]);

  useEffect(() => {
    if (started.current) return;
    started.current = true;
    void loadGame().then((result) => {
      if (result.kind === "refused" && result.status !== 401) setFailure(result.error.message);
    });
  }, []);

  const view = envelope?.state ?? null;
  const gate = envelope ? gateFor(envelope, session) : null;
  const away = view !== null && (FULL_SCREEN_GATES.has(gate!) || !view.phone);

  useEffect(() => {
    if (away) router.replace(HJEM_HREF);
  }, [away, router]);

  const bar = offline && <OfflineBar onRetry={pendingAction ? undefined : retryNow} />;

  if (!view || away || !view.phone) {
    return (
      <AppShell>
        <div className={styles.status}>
          {bar}
          {failure ? (
            <>
              <h1>{MESSAGES_TITLE}</h1>
              <p>{failure}</p>
            </>
          ) : offline && !view ? (
            <h1>{MESSAGES_TITLE}</h1>
          ) : (
            <p>Laster …</p>
          )}
        </div>
      </AppShell>
    );
  }

  const phone = view.phone;
  const row =
    messageKey === undefined ? null : (phone.rows.find((r) => r.key === messageKey) ?? null);
  const title =
    messageKey === undefined
      ? MESSAGES_TITLE
      : row
        ? `${row.sender_name}, ${row.month_name}`
        : MESSAGE_NOT_FOUND_TITLE;
  const month = view.calendar?.month ?? 0;
  return (
    <AppShell
      tabs={GAME_TABS}
      current="Mobil"
      badges={{ Mobil: unreadMessages(view, session).length }}
      dots={tabDots(view)}
    >
      {bar}
      <FocusManager gateKey={`phone:${month}:${messageKey ?? ""}`} title={title} message={chrome}>
        {messageKey === undefined ? (
          <Inbox phone={phone} session={session} />
        ) : (
          <Thread
            row={row}
            view={view}
            saving={pendingAction !== null}
            offline={offline}
            stillTrying={pendingAction?.stillTrying ?? false}
            answer={answerFor(view, row)}
          />
        )}
      </FocusManager>
    </AppShell>
  );
}
