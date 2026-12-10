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
