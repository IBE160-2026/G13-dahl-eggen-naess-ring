// UI chrome the game client shows or announces (AD-13: the frontend owns chrome text).
export const TRANSPORT_MESSAGE = "Fikk ikke kontakt med LifeMode. Sjekk nettet og prøv igjen.";
export const SAVING_MESSAGE = "Lagrer …";
/** Replaces «Lagrer …» on the saving control after `client_times.saving_notice_s` (FR-6). */
export const STILL_TRYING_MESSAGE = "Prøver fortsatt …";
/** The button that sends a pending retry at once (FR-6), and retries a failed load. */
export const RETRY_LABEL = "Prøv igjen";
/** The offline bar's text (EXPERIENCE: State Patterns → Offline; FR-8). */
export const OFFLINE_MESSAGE = "Ingen nett. Du kan se, men ikke velge, før du er på nett igjen.";
/** Announced once when the connection is back (decided by the human, 2026-12-06). */
export const ONLINE_AGAIN_MESSAGE = "Du er på nett igjen.";
export const OTHER_DEVICE_MESSAGE = "Spillet ble oppdatert på en annen enhet.";
export const FIGURES_CHANGED_MESSAGE = "Tallene i spillet er oppdatert. Se over og velg på nytt.";
/** Where a 401 on a game route goes (AD-18). */
export const LOGGED_OUT_HREF = "/logg-inn?utlogget=1";
/** The amount field's own checks before sending (EXPERIENCE «Amount missing or not whole
 *  kroner», Story 3.1): nothing typed, and anything that isn't a whole number. */
export const AMOUNT_MISSING_MESSAGE = "Skriv et beløp.";
export const AMOUNT_NOT_WHOLE_MESSAGE = "Skriv beløpet i hele kroner, uten øre.";
/** A number too large to send exactly (above `Number.MAX_SAFE_INTEGER`): no source holds
 *  it, and JSON would round it. */
export const AMOUNT_TOO_LARGE_MESSAGE = "Beløpet er for stort.";
/** Announced after a transfer when the newest transaction isn't this move (another
 *  device's came after it). */
export const MOVED_MESSAGE = "Pengene er flyttet.";
/** Before the server's message, when an amount refusal lands after the player left the
 *  screen with the field: the notice says what didn't happen. */
export const NOT_MOVED_MESSAGE = "Pengene ble ikke flyttet.";
/** The job view's title and tab (EXPERIENCE word table; Story 6.3). */
export const JOB_TITLE = "Jobb";
/** Announced after a job is taken (Story 6.3): the job's start, from the view. */
export function jobTakenMessage(startsText: string): string {
  return `Du tok jobben. ${startsText}.`;
}
/** Announced after the player quits (Story 6.3). */
export const JOB_QUIT_MESSAGE = "Du har sagt opp jobben.";
/** Announced after the player asks for hours (Story 6.6): the answer comes next month. */
export function hoursAskedMessage(direction: "more" | "fewer"): string {
  return `Du har spurt om ${direction === "more" ? "flere" : "færre"} timer. Sjefen svarer neste måned.`;
}
/** Announced after an employer offer is answered (Story 6.6). */
export function offerAnsweredMessage(answer: "yes" | "no"): string {
  return answer === "yes" ? "Du sa ja takk." : "Du sa nei takk.";
}
/** Announced after the extra shifts are ended (Story 6.6). */
export const EXTRA_SHIFTS_ENDED_MESSAGE = "Ekstravaktene er avsluttet.";
/** Announced after an everyday cost is stopped from the bank (Story 3.3). */
export function costStoppedMessage(title: string): string {
  return `${title} er stoppet.`;
}
/** The hub's line after «Ferdig for nå» on the year end (Story 4.1, AD-17). A draft. */
export const SAVED_LINE = "Alt er lagret. Du kan fortsette når du vil.";

// The phone's chrome (Story 5.1; EXPERIENCE word table). They depend on the page session,
// so the frontend writes them; message texts and the inbox's headings come from the engine.
/** The count of new messages on the sticker: «1 ny», «2 nye». */
export function newCountText(count: number): string {
  return count === 1 ? "1 ny" : `${count} nye`;
}
/** The sticker's accessible name: «1 ny melding», «2 nye meldinger». */
export function newCountName(count: number): string {
  return count === 1 ? "1 ny melding" : `${count} nye meldinger`;
}
/** The visible line under the toast's text when more are new: «og 1 til». */
export function moreText(more: number): string {
  return `og ${more} til`;
}
/** Announced with the hub when the month opens with new messages (UX-DR18). */
export function arrivalSentence(sender: string, more: number): string {
  return more > 0 ? `Ny melding fra ${sender}, og ${more} til.` : `Ny melding fra ${sender}.`;
}
export const MESSAGES_TITLE = "Meldinger";
/** The phone sticker's text with no new message: the tab's name. */
export const MESSAGES_TAB = "Mobil";
export const NO_MESSAGES = "Ingen meldinger ennå.";
export const MESSAGE_NOT_FOUND_TITLE = "Fant ikke meldingen";
export const MESSAGE_NOT_FOUND = "Denne meldingen finnes ikke i mobilen din.";
export const TO_MESSAGES = "Til meldingene";
export const BACK_TO_MESSAGES = "Tilbake til meldingene";
/** The inbox screen's round back link below 768px, as the bank's. */
export const BACK_TO_HOME = "Tilbake til Hjem";
/** Hidden before the sender's name in the toast's link, so it says what it is when
 *  nothing was announced (after a reload). */
export const NEW_MESSAGE_FROM = "Ny melding fra";
export const CLOSE_TOAST = "Lukk varselet";
/** Read after a new row's text, where the coral dot shows it. */
export const UNREAD_LABEL = "Ny";

// Open options (Story 5.4; EXPERIENCE «Open options»). The name, price, status and button
// label come from the engine; the bank's heading and the announcement are chrome.
/** The bank's section of open options (FR-48). */
export const OPEN_OPTIONS_HEADING = "Kan kjøpes eller selges";
/** Announced after an open option is taken, from the bank or its offer. */
export function optionTakenMessage(name: string): string {
  return `${name} er kjøpt.`;
}
/** Announced after the moped is sold from the bank (Story 8.3). */
export const MOPED_SOLD_MESSAGE = "Mopeden er solgt.";
/** Announced after the gift moped is taken in its offer's thread (Story 8.4). */
export const GIFT_MOPED_TAKEN_MESSAGE = "Du tok imot mopeden.";

// The month plan's chrome (Story 6.1; EXPERIENCE word table, «Add list», «No job»). The
// evenings, the activities, their cost and effect, the locks and the totals come from the
// engine's `plan` part; the screen's name, the buttons and the announcements are chrome.
/** The plan's tab and page title. */
export const PLAN_TITLE = "Plan";
/** The empty evening's button below 1100px, which opens the add list in a sheet. */
export const ADD_LABEL = "Legg til";
/** The empty evening's quiet hint from 1100px, where the list is always beside it. */
export const PICK_IN_LIST = "Velg i lista →";
/** The add list's heading and its two filters (toggle buttons). */
export const ADD_LIST_HEADING = "Legg til en aktivitet";
export const LEISURE_FILTER = "Fritid";
export const WORK_FILTER = "Jobb";
/** The Jobb filter with no job, or a job and no one-off shifts this month (Story 6.7). */
export const NO_JOB_YET = "Du har ingen jobb ennå.";
export const NO_SHIFTS = "Ingen vakter denne måneden.";
/** A one-off shift in /jobb (Story 6.7): the link that opens Plan with Jobb chosen, and the
 *  chip once it is placed (DESIGN «One-off shift row»). */
export const TO_PLAN_LABEL = "Til planen";
export const IN_PLAN_LABEL = "I planen";
/** A placed activity's mark in the add list. */
export const PLACED_LABEL = "Planlagt";
/** The round × on a filled evening: «Fjern Kafé med en venn fra Kveld 1». */
export function removeLabel(title: string, evening: string): string {
  return `Fjern ${title} fra ${evening}`;
}
/** Announced after a place: «Kafé med en venn er lagt på Kveld 1.» */
export function activityPlacedMessage(title: string, evening: string): string {
  return `${title} er lagt på ${evening}.`;
}
/** Announced after a remove: «Kveld 1 er tom igjen.» */
export function eveningEmptyMessage(evening: string): string {
  return `${evening} er tom igjen.`;
}
/** Announced after «Samme kvelder som i <måned>»: whether any of last month's activities
 *  were placed («Planen er fylt ut.» only when no free evening is left, PR #379), the
 *  plan's summary, and how many didn't fit. */
export function repeatedMessage(
  summary: string,
  placed: number,
  notPlaced: number,
  free: number,
): string {
  const lead =
    placed === 0
      ? "Ingen av aktivitetene kom med."
      : free === 0
        ? "Planen er fylt ut."
        : "Aktivitetene fra forrige måned er lagt inn.";
  if (notPlaced === 0 || placed === 0) return `${lead} ${summary}.`;
  const rest =
    notPlaced === 1 ? "1 aktivitet kom ikke med" : `${notPlaced} aktiviteter kom ikke med`;
  return `${lead} ${summary}. ${rest}.`;
}

/** The name of the list of «Ble ikke noe av» notes on Hjem and the ending (Story 6.2). */
export const DROPPED_NOTES_LABEL = "Aktiviteter som ikke ble noe av";
/** An invitation's two actions in its thread, and the line once it is placed (Story 6.2,
 *  UX-DR17). «Nei takk» only goes back to the inbox. */
export const INVITATION_PLACE = "Legg i planen";
export const INVITATION_DECLINE = "Nei takk";
export const INVITATION_PLACED = "Lagt i planen.";
/** An invitation in its own month whose activity can't be placed now (a flag changed since
 *  it arrived, or no plan), when the plan gives no reason of its own (review of #389). */
export const INVITATION_UNAVAILABLE = "Du kan ikke legge denne i planen nå.";
/** An invitation after its month: «Invitasjonen gjaldt bare i mars.» */
export function invitationOverText(month: string): string {
  return `Invitasjonen gjaldt bare i ${month}.`;
}

/** The name of the list of last month's activities a repeat couldn't place. */
export const NOT_PLACED_LABEL = "Kom ikke med";

/** «Om tallene» (surface 27, Story 9.3): the menu row, the route's title and its h1. */
export const ABOUT_NUMBERS_TITLE = "Om tallene";
export const ABOUT_NUMBERS_HREF = "/om-tallene";
