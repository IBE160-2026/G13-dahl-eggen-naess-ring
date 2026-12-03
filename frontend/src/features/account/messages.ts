// Form copy for the account screens (AD-13: the frontend owns form error texts, keyed by
// `fields[].code` and the account codes, worded as in EXPERIENCE's State Patterns).
import type { FieldCode, ResetBy } from "@/shared/api/client";

export type SignUpField = "email" | "password" | "nickname";

/** The form's order: errors are listed and focused in it. */
export const SIGN_UP_FIELDS: readonly SignUpField[] = ["email", "password", "nickname"];

const FIELD_MESSAGES: Record<SignUpField, Partial<Record<FieldCode, string>>> = {
  email: {
    invalid_email: "Skriv en hel e-postadresse, som navn@eksempel.no.",
    // Shown with links by the form; this is the text without them.
    email_in_use:
      "Det finnes allerede en bruker med denne e-posten. Logg inn eller lag nytt passord.",
    // Playtest only (FR-50; EXPERIENCE: Sign-up closed). No links, and never a hint of a user.
    sign_up_closed:
      "Påmeldingen er bare for inviterte testere. Bruk e-postadressen invitasjonen ble sendt til, eller ta kontakt med teamet.",
  },
  password: {
    too_short: "Passordet må ha minst 8 tegn.",
    too_long: "Passordet kan ha høyst 128 tegn.",
  },
  nickname: {
    too_short: "Kallenavnet må ha minst 2 tegn.",
    too_long: "Kallenavnet kan ha høyst 16 tegn.",
    invalid_chars: "Bruk bare bokstaver, tall, mellomrom og bindestrek.",
  },
};

const FALLBACK: Partial<Record<FieldCode, string>> = {
  missing: "Fyll ut dette feltet.",
  wrong_type: "Sjekk dette feltet og prøv igjen.",
};

export function fieldMessage(field: SignUpField, code: FieldCode): string {
  return FIELD_MESSAGES[field][code] ?? FALLBACK[code] ?? FALLBACK.wrong_type!;
}

/** `email_in_use`, split around its two links (EXPERIENCE: Email in use). */
export const EMAIL_IN_USE = {
  lead: "Det finnes allerede en bruker med denne e-posten.",
  login: { text: "Logg inn", href: "/logg-inn" },
  between: "eller",
  reset: { text: "lag nytt passord", href: "/glemt-passord" },
} as const;

export const RATE_LIMITED_MESSAGE = "For mange forsøk herfra. Prøv igjen om en stund.";
// The transport message is shared with the game client (rule of two, AD-21).
export { TRANSPORT_MESSAGE } from "@/shared/api/messages";

/** Login (EXPERIENCE: Login failed, Logged out elsewhere; FR-2, FR-5). */
export const LOGIN_FAILED = "Feil e-post eller passord.";
export const LOGIN_PAUSED = "Prøv igjen om en stund, eller lag nytt passord.";
export const LOGGED_OUT_ELSEWHERE = "Du ble logget ut. Logg inn igjen for å spille videre.";

/** Deleting the user (EXPERIENCE: Password wrong; FR-44): on the password field. */
export const WRONG_PASSWORD = "Feil passord.";
/** Deleting the user, after a 204 (FR-44, UX-DR33): announced as the player lands on `/`. */
export const ACCOUNT_DELETED = "Brukeren er slettet.";

/** Where a game route sends a 401, and where logout everywhere lands (AD-18). */
export { LOGGED_OUT_HREF } from "@/shared/api/messages";

/** Reset requested, surface 04 (EXPERIENCE: Reset requested; FR-3, NFR-11): the same text for
 *  every address, picked by the response's `reset_by` (AD-11). */
export const RESET_REQUESTED: Record<ResetBy, { heading: string; text: string }> = {
  email: {
    heading: "Sjekk e-posten din",
    text: "Har du bruker med denne e-posten, har vi sendt deg en lenke. Den virker én gang, i 60 minutter.",
  },
  team: {
    heading: "Ta kontakt med teamet",
    text: "I testperioden sender vi ikke e-post. Ta kontakt med teamet, så får du en ny lenke på samme måte som du fikk invitasjonen.",
  },
};

/** Surface 29 (EXPERIENCE: Reset link used or expired, Reset link incomplete; FR-3). */
export const RESET_LINK_GONE: Record<ResetBy, string> = {
  email: "Lenken virker ikke lenger. Den er brukt, for gammel eller byttet ut med en nyere lenke.",
  team: "Lenken virker ikke lenger. Ta kontakt med teamet for ny lenke.",
};
export const NEW_LINK = { text: "Få en ny lenke", href: "/glemt-passord" } as const;
export const RESET_LINK_INCOMPLETE =
  "Lenken er ikke hel. Åpne lenken på nytt fra meldingen du fikk.";
export const PASSWORD_CHANGED = "Passordet er endret.";

/** Why a locked menu or sheet control can't be used (#210, UX-DR5): a visible status line
 *  that every locked control points at with aria-describedby, shown only while a request is
 *  in flight. */
export const WAITING_FOR_ANSWER = "Venter på svar …";
export const LOADING_NICKNAME = "Henter kallenavnet …";
/** The page's first GET /api/game failed: the «Kallenavn» row stays locked, and says why. */
export const NICKNAME_FAILED = "Fikk ikke hentet kallenavnet. Last inn siden på nytt.";
