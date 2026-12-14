"use client";

// Surface 16, «Jobb» (FR-47, FR-48, FR-56, UX-DR3; DESIGN «Phone, bank and job»; mockup
// V.jobb `job()`; EXPERIENCE «No job»; Story 6.3). From the top: a round back link to Hjem
// below 768px and the h1. With a job, a card names the workplace (h2) with the role and the
// rate, then «Faste timer», the hours this month, «Mest du kan jobbe» and the expected pay
// («Lønn i april»), and the engine's start or end line. Under it «Si opp jobben» (danger,
// DESIGN «danger») with what the player would have without the job; with the engine's
// `quit_locked_reason` (already quit, the setup, the last month, a finished life) it is a
// locked button with that reason. Then the open offers under «Ledige jobber» (`JobOffer`),
// or, with none, when the next job opens. Every figure and game text comes from the view
// (AD-13); the labels here are UI chrome.
//
// Taking or quitting is an action with the Saving state, locked offline. On success it is
// announced, and focus goes to the job card's heading. A refusal is the chrome line. One-off
// shifts, hours requests and the employer's other offers come with Stories 6.6 and 6.7.
//
// Story 6.4: the summer job taken shows as its own card under the job (or «Du har ingen
// jobb.»), from the take through its July: the title (h2), workplace and role, the terms
// with the hours it gets, and the engine's status («Starter i juli», «Betalt i juli.», or
// why it was cut or cancelled). Its offer is one of «Ledige jobber»; after a take focus
// goes to the summer card. When the next job opens is said whenever the engine says it,
// also beside the summer offer.
//
// Story 6.6 (FR-47, FR-56, UX-DR19): under «Si opp jobben» the job held has «Spør om flere
// timer» and «Spør om færre timer» (`ask_hours`), locked with the engine's reason («Svar på
// tilbudet først.», the turn lock, month 59's), or, once asked, the engine's pending line
// («Du har spurt om flere timer. Sjefen svarer i mai.»), which takes focus. Extra shifts taken
// show in the job card with their hours, «Slutter etter <måned>» and «Avslutt
// ekstravaktene» (`end_extra_shifts`) with what next month is like without them; once ended
// the button is locked, reads «Avsluttet» and keeps focus. The employer's offers follow
// under «Fra sjefen», newest first (`WorkOfferCard`), each answered with «Ja takk» / «Nei
// takk». The Jobb tab's dot is the engine's `job.dot`.
//
// Story 6.7 (FR-47, FR-56, DESIGN «One-off shift row»): this month's one-off shifts under
// the engine's heading («Vakter du kan ta i november»), each with its name, «4 t · +546 kr
// lønn i desember» and a small «Til planen» link to /plan#jobb (Plan with Jobb pressed),
// where they are placed; once placed the row has the chip «I planen». No date. F6 (#529):
// a shift the plan can't take has «Til planen» locked, with the plan's own reason under
// its meta line (`locked_reason`: the turn lock or «For mange timer: …»). Full evenings
// keep the link: the plan is where an activity is removed to make room.
//
// Story 9.3: «Forenklet» D12 and D2 once the part-time job has opened, and D13 with the
// full-time job, one note at a time under the h1, then behind the (i) beside it.
import Link from "next/link";
import { useRouter } from "next/navigation";
import { useRef } from "react";
import { JobOffer, PreviewLines } from "@/features/work/JobOffer";
import { disclosuresFor } from "@/features/explain/disclosures";
import { WorkOfferCard } from "@/features/work/WorkOfferCard";
import type { PlayerView } from "@/shared/api/client";
import { retryNow, savingMessage, sendAction, type PendingAction } from "@/shared/api/game";
import {
  JOB_QUIT_MESSAGE,
  JOB_TITLE,
  LOGGED_OUT_HREF,
  EXTRA_SHIFTS_ENDED_MESSAGE,
  IN_PLAN_LABEL,
  TO_PLAN_LABEL,
  hoursAskedMessage,
} from "@/shared/api/messages";
import { Button } from "@/shared/ui/Button/Button";
import type { PageSession } from "@/shared/api/store";
import { ChromeLine } from "@/shared/ui/ChromeLine/ChromeLine";
import { DisclosureInfo, DisclosureNote, HeadingRow } from "@/shared/ui/Disclosure/Disclosure";
import { Icon } from "@/shared/ui/Icon/Icon";
import { announce } from "@/shared/ui/LiveRegion/announce";
import { LockedButton } from "@/shared/ui/LockedButton/LockedButton";
import { OFFLINE_BAR_ID } from "@/shared/ui/OfflineBar/OfflineBar";
import styles from "./Job.module.css";

export const BACK_LABEL = "Tilbake til Hjem";
export const HOURS_LABEL = "Faste timer";
export const MONTH_HOURS_LABEL = "Timer";
export const LIMIT_LABEL = "Mest du kan jobbe";
export const QUIT_LABEL = "Si opp jobben";
export const QUIT_PREVIEW_LEAD = "Uten jobben:";
export const OFFERS_HEADING = "Ledige jobber";
export const NO_JOB = "Du har ingen jobb.";
export const ASK_MORE_LABEL = "Spør om flere timer";
export const ASK_FEWER_LABEL = "Spør om færre timer";
export const EXTRA_SHIFTS_LABEL = "Ekstravakter";
export const END_EXTRA_LABEL = "Avslutt ekstravaktene";
export const EXTRA_ENDED_LABEL = "Avsluttet";
export const END_PREVIEW_LEAD = "Uten ekstravaktene:";
export const EMPLOYER_HEADING = "Fra sjefen";

type Direction = "more" | "fewer";

type JobPart = NonNullable<PlayerView["job"]>;

type JobProps = {
  view: PlayerView;
  job: JobPart;
  pendingAction: PendingAction | null;
  offline: boolean;
  chrome: string | null;
  /** The page session: the «Forenklet» disclosures marked as seen in this page (Story 9.3). */
  session?: PageSession | null;
};

export function Job({ view, job, pendingAction, offline, chrome, session = null }: JobProps) {
  const disclosures = disclosuresFor(view, session, "job");
  const router = useRouter();
  const currentHeading = useRef<HTMLHeadingElement>(null);
  const summerHeading = useRef<HTMLHeadingElement>(null);
  const noJobLine = useRef<HTMLParagraphElement>(null);
  const saving = pendingAction !== null;
  const stillTrying = pendingAction?.stillTrying ?? false;
  const quitting = pendingAction?.action.type === "quit_job";
  const asking = pendingAction?.action.type === "ask_hours" ? pendingAction.action.direction : null;
  const ending = pendingAction?.action.type === "end_extra_shifts";
  const hoursLine = useRef<HTMLParagraphElement>(null);
  const extraActions = useRef<HTMLDivElement>(null);
  const current = job.current;
  const hours = job.hours;
  const extra = job.extra_shifts;

  /** The job card's heading, or «Du har ingen jobb.» when a job quit before it started is gone. */
  function focusCurrent() {
    (currentHeading.current ?? noJobLine.current)?.focus();
  }

  /** The summer card's heading, after the summer job is taken. */
  function focusSummer() {
    (summerHeading.current ?? currentHeading.current ?? noJobLine.current)?.focus();
  }

  async function quit() {
    if (saving || offline || !current || current.quit_locked_reason) return;
    const outcome = await sendAction({ type: "quit_job" }, view);
    if (outcome === "logged-out") {
      router.replace(LOGGED_OUT_HREF);
      return;
    }
    if (outcome !== "sent") return;
    announce(JOB_QUIT_MESSAGE);
    requestAnimationFrame(focusCurrent);
  }

  async function ask(direction: Direction) {
    if (saving || offline || !hours || hours.locked_reason || hours.pending_text) return;
    const outcome = await sendAction({ type: "ask_hours", direction }, view);
    if (outcome === "logged-out") {
      router.replace(LOGGED_OUT_HREF);
      return;
    }
    if (outcome !== "sent") return;
    announce(hoursAskedMessage(direction));
    requestAnimationFrame(() => (hoursLine.current ?? currentHeading.current)?.focus());
  }

  async function endExtra() {
    if (saving || offline || !extra || extra.ended || extra.locked_reason) return;
    const outcome = await sendAction({ type: "end_extra_shifts" }, view);
    if (outcome === "logged-out") {
      router.replace(LOGGED_OUT_HREF);
      return;
    }
    if (outcome !== "sent") return;
    announce(EXTRA_SHIFTS_ENDED_MESSAGE);
    // The locked «Avsluttet» keeps focus; extra shifts that hadn't started are gone, so
    // focus falls back to the job card.
    requestAnimationFrame(() =>
      (extraActions.current?.querySelector("button") ?? currentHeading.current)?.focus(),
    );
  }

  function askButton(direction: Direction, label: string) {
    if (!hours) return null;
    if (hours.locked_reason) {
      return (
        <LockedButton variant="secondary" reason={hours.locked_reason}>
          {label}
        </LockedButton>
      );
    }
    const mine = asking === direction;
    return (
      <Button
        variant="secondary"
        saving={mine}
        locked={offline || (saving && !mine)}
        aria-describedby={offline ? OFFLINE_BAR_ID : undefined}
        onClick={() => void ask(direction)}
      >
        {mine ? savingMessage(pendingAction) : label}
      </Button>
    );
  }

  return (
    <div className={styles.job}>
      <div className={styles.head}>
        <Link href="/hjem" className={styles.back} aria-label={BACK_LABEL}>
          <Icon name="back" />
        </Link>
        <HeadingRow>
          <h1 tabIndex={-1}>{JOB_TITLE}</h1>
          <DisclosureInfo disclosures={disclosures} />
        </HeadingRow>
      </div>
      <DisclosureNote disclosures={disclosures} />

      {(chrome || stillTrying) && (
        <ChromeLine onRetry={stillTrying ? retryNow : undefined}>{chrome}</ChromeLine>
      )}

      {current ? (
        <section className={styles.card} aria-labelledby="job-current">
          <h2 id="job-current" ref={currentHeading} tabIndex={-1} className={styles.heading}>
            {current.workplace}
          </h2>
          <p className={styles.meta}>
            {current.role} · {current.rate_text}
          </p>
          <dl className={styles.kv}>
            <div>
              <dt>{HOURS_LABEL}</dt>
              <dd>{current.weekly_text}</dd>
            </div>
            <div>
              <dt>{MONTH_HOURS_LABEL}</dt>
              <dd>{current.month_hours_text}</dd>
            </div>
            <div>
              <dt>{LIMIT_LABEL}</dt>
              <dd>{current.limit_text}</dd>
            </div>
            <div>
              <dt>{current.pay_label}</dt>
              <dd>{current.pay_text}</dd>
            </div>
          </dl>
          {current.starts_text && <p className={styles.meta}>{current.starts_text}</p>}
          {current.ends_text && <p className={styles.meta}>{current.ends_text}</p>}
          <div className={styles.quit}>
            {current.quit_locked_reason ? (
              <LockedButton variant="danger" reason={current.quit_locked_reason}>
                {QUIT_LABEL}
              </LockedButton>
            ) : (
              <Button
                variant="danger"
                saving={quitting}
                locked={offline || (saving && !quitting)}
                aria-describedby={offline ? OFFLINE_BAR_ID : undefined}
                onClick={() => void quit()}
              >
                {quitting ? savingMessage(pendingAction) : QUIT_LABEL}
              </Button>
            )}
            {current.quit_preview && (
              <div className={styles.quitPreview}>
                <p className={styles.meta}>{QUIT_PREVIEW_LEAD}</p>
                <PreviewLines preview={current.quit_preview} />
              </div>
            )}
          </div>
          {extra && (
            <div className={styles.extra}>
              <h3 className={styles.subheading}>{EXTRA_SHIFTS_LABEL}</h3>
              <p className={styles.summerTerms}>{extra.text}</p>
              <p className={styles.meta}>{extra.status_text}</p>
              <div ref={extraActions} className={styles.quit}>
                {extra.ended ? (
                  <LockedButton variant="secondary" reason={extra.status_text}>
                    {EXTRA_ENDED_LABEL}
                  </LockedButton>
                ) : extra.locked_reason ? (
                  <LockedButton variant="secondary" reason={extra.locked_reason}>
                    {END_EXTRA_LABEL}
                  </LockedButton>
                ) : (
                  <Button
                    variant="secondary"
                    saving={ending}
                    locked={offline || (saving && !ending)}
                    aria-describedby={offline ? OFFLINE_BAR_ID : undefined}
                    onClick={() => void endExtra()}
                  >
                    {ending ? savingMessage(pendingAction) : END_EXTRA_LABEL}
                  </Button>
                )}
                {extra.end_preview && (
                  <div className={styles.quitPreview}>
                    <p className={styles.meta}>{END_PREVIEW_LEAD}</p>
                    <PreviewLines preview={extra.end_preview} />
                  </div>
                )}
              </div>
            </div>
          )}
          {hours && (
            <div className={styles.hours}>
              {hours.pending_text ? (
                <p ref={hoursLine} tabIndex={-1} className={styles.meta}>
                  {hours.pending_text}
                </p>
              ) : (
                <div className={styles.askRow}>
                  {askButton("more", ASK_MORE_LABEL)}
                  {askButton("fewer", ASK_FEWER_LABEL)}
                </div>
              )}
            </div>
          )}
        </section>
      ) : (
        <p ref={noJobLine} tabIndex={-1} className={styles.none}>
          {NO_JOB}
        </p>
      )}

      {job.shifts && (
        <section className={styles.card} aria-labelledby="job-shifts">
          <h2 id="job-shifts" className={styles.heading}>
            {job.shifts.heading}
          </h2>
          <ul className={styles.shifts}>
            {job.shifts.items.map((shift) => (
              <li key={shift.id} className={styles.shift}>
                <div>
                  <h3 id={`job-shift-${shift.id}`} className={styles.subheading}>
                    {shift.title}
                  </h3>
                  <p className={styles.meta}>{shift.meta}</p>
                  {!shift.placed && shift.locked_reason && (
                    <p id={`job-shift-${shift.id}-reason`} className={styles.meta}>
                      {shift.locked_reason}
                    </p>
                  )}
                </div>
                {shift.placed ? (
                  <span className={styles.inPlan}>
                    <Icon name="check" size="sm" />
                    {IN_PLAN_LABEL}
                  </span>
                ) : shift.locked_reason ? (
                  // The small pill, locked (UX-DR11): focusable, never `disabled`, and
                  // the reason under the meta line is read with it.
                  <button
                    type="button"
                    aria-disabled="true"
                    aria-describedby={`job-shift-${shift.id}-reason job-shift-${shift.id}`}
                    className={`${styles.toPlan} ${styles.toPlanLocked}`}
                  >
                    {TO_PLAN_LABEL}
                  </button>
                ) : (
                  <Link
                    href="/plan#jobb"
                    className={styles.toPlan}
                    aria-describedby={`job-shift-${shift.id}`}
                  >
                    {TO_PLAN_LABEL}
                  </Link>
                )}
              </li>
            ))}
          </ul>
        </section>
      )}

      {job.summer && (
        <section className={styles.card} aria-labelledby="job-summer">
          <h2 id="job-summer" ref={summerHeading} tabIndex={-1} className={styles.heading}>
            {job.summer.title}
          </h2>
          <p className={styles.meta}>
            {job.summer.workplace} · {job.summer.role}
          </p>
          <p className={styles.summerTerms}>{job.summer.terms}</p>
          <p className={styles.meta}>{job.summer.status_text}</p>
        </section>
      )}

      {job.employer_offers.length > 0 && (
        <section className={styles.offers} aria-labelledby="job-employer">
          <h2 id="job-employer" className={styles.heading}>
            {EMPLOYER_HEADING}
          </h2>
          {job.employer_offers.map((offer) => (
            <WorkOfferCard
              key={`${offer.kind}-${offer.month}`}
              view={view}
              offer={offer}
              pendingAction={pendingAction}
              offline={offline}
              headingId={`job-work-offer-${offer.kind}-${offer.month}`}
              level={3}
            />
          ))}
        </section>
      )}

      {job.offers.length > 0 && (
        <section className={styles.offers} aria-labelledby="job-offers">
          <h2 id="job-offers" className={styles.heading}>
            {OFFERS_HEADING}
          </h2>
          {job.offers.map((offer) => (
            <JobOffer
              key={offer.option}
              view={view}
              offer={offer}
              pendingAction={pendingAction}
              offline={offline}
              headingId={`job-offer-${offer.option}`}
              level={3}
              onTaken={offer.option === "summer_job" ? focusSummer : focusCurrent}
            />
          ))}
        </section>
      )}
      {job.next_text && <p className={styles.next}>{job.next_text}</p>}
    </div>
  );
}
