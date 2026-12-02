// Form copy for the account screens (AD-13: the frontend owns form error texts, keyed by
// `fields[].code` and the account codes, worded as in EXPERIENCE's State Patterns).
import type { FieldCode } from "@/shared/api/client";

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
export const TRANSPORT_MESSAGE = "Fikk ikke kontakt med LifeMode. Sjekk nettet og prøv igjen.";

/** Login (EXPERIENCE: Login failed, Logged out elsewhere; FR-2, FR-5). */
export const LOGIN_FAILED = "Feil e-post eller passord.";
export const LOGIN_PAUSED = "Prøv igjen om en stund, eller lag nytt passord.";
export const LOGGED_OUT_ELSEWHERE = "Du ble logget ut. Logg inn igjen for å spille videre.";

/** Where a game route sends a 401, and where logout everywhere lands (AD-18). */
export const LOGGED_OUT_HREF = "/logg-inn?utlogget=1";
