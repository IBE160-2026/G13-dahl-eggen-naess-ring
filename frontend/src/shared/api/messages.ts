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
/** The hub's line after «Ferdig for nå» on the year end (Story 4.1, AD-17). A draft. */
export const SAVED_LINE = "Alt er lagret. Du kan fortsette når du vil.";
