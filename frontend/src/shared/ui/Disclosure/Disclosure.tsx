"use client";

// «Forenklet» (FR-40, UX-DR28; DESIGN «Disclosure», `components.disclosure`; mockup `.note.disc`
// and `.ibtn`; Story 9.3). Three parts, used on the seven screens with a disclosure (plan,
// bank, job, hub, recap, ending, and the crisis step, #426):
//
// - `DisclosureNote`: the first time a mechanism is on screen, under the screen's heading.
//   The past-choice note's shape: paper, a 32px round cobalt (i), the cobalt label «Forenklet»
//   and the engine's text at most 62ch wide, then a small secondary «Skjønner». «Skjønner»
//   sends `acknowledgeDisclosure` (single-flight, never retried by itself). Before it does,
//   the note asks the screen's (i) to take focus once the stored id shows there; on success
//   the note goes and focus moves to the (i), and the one live region says where the text
//   went. Offline or after a failure the note stays, an error line shows, the button reads
//   «Prøv igjen», and the ask is cancelled. It is a `role="note"` named by its label, not an
//   `<aside>`, since a complementary landmark inside `<main>` fails axe.
// - `DisclosureInfo`: the 24px cobalt round (i) beside the heading, once a disclosure of the
//   screen is seen. It opens a sheet with the seen texts and the pointer to «Om tallene».
// - `HeadingRow`: a flex row holding the heading and the (i). The (i) sits beside the
//   heading, never inside it, so the heading's accessible name stays its own text.
//
// Every text but the chrome (the button words, the pointer, the errors and the announcement)
// comes from the view (AD-13). Only announce()'s region is live.
import { useEffect, useId, useRef, useState, type ReactNode } from "react";
import type { components } from "@/shared/api/schema";
import { acknowledgeDisclosure, type AcknowledgeOutcome } from "@/shared/api/disclosures";
import { RETRY_LABEL, SAVING_MESSAGE, TRANSPORT_MESSAGE } from "@/shared/api/messages";
import { Button } from "../Button/Button";
import { Icon } from "../Icon/Icon";
import { announce } from "../LiveRegion/announce";
import { Sheet } from "../Sheet/Sheet";
import styles from "./Disclosure.module.css";

/** One active disclosure, as the view's `explain.disclosures` sends it. */
export type Disclosure = components["schemas"]["ExplainDisclosure"];
export type DisclosureScreen = Disclosure["screen"];

/** A screen's disclosures: its first unseen one as the note, and the seen ones behind the (i). */
export type ScreenDisclosures = {
  screen: DisclosureScreen;
  note: Disclosure | null;
  seen: readonly Disclosure[];
};

export const UNDERSTOOD_LABEL = "Skjønner";
/** The sheet's pointer to the page with all of them (mockup sheet `d26`). */
export const ABOUT_POINTER = "Alle forklaringene står under Om tallene i menyen.";
/** Read after «Skjønner» succeeds (mockup `[data-disc]`). */
export const MOVED_ANNOUNCEMENT = "Forklaringen ligger bak i-knappen og under Om tallene.";
export const OFFLINE_ERROR = "Du er ikke på nett. Prøv igjen når du er på nett.";
export const REFUSED_ERROR = "Det ble ikke lagret. Prøv igjen.";

const ERRORS: Partial<Record<AcknowledgeOutcome, string>> = {
  offline: OFFLINE_ERROR,
  transport: TRANSPORT_MESSAGE,
  refused: REFUSED_ERROR,
};

// The note's ask to the screen's (i): focus yourself once disclosure `id` is behind you.
let focusAsk: { screen: DisclosureScreen; id: string } | null = null;

function askFocus(screen: DisclosureScreen, id: string): void {
  focusAsk = { screen, id };
}

function cancelFocus(id: string): void {
  if (focusAsk?.id === id) focusAsk = null;
}

type DisclosureNoteProps = {
  disclosures: ScreenDisclosures;
  className?: string;
};

export function DisclosureNote({ disclosures, className }: DisclosureNoteProps) {
  const { note, screen } = disclosures;
  const ids = useId();
  const [pending, setPending] = useState(false);
  const pendingRef = useRef(false);
  const [error, setError] = useState<{ id: string; message: string } | null>(null);
  // The id this note asked the (i) to focus for. Leaving the screen withdraws the ask, so a
  // «Skjønner» that succeeds after the player left never moves focus on a later visit.
  const asked = useRef<string | null>(null);
  useEffect(
    () => () => {
      if (asked.current) cancelFocus(asked.current);
    },
    [],
  );
  if (!note) return null;
  const shownError = error?.id === note.id ? error.message : null;
  const labelId = `${ids}-label`;
  const errorId = `${ids}-error`;

  async function understood(id: string) {
    if (pendingRef.current) return;
    pendingRef.current = true;
    setPending(true);
    setError(null);
    askFocus(screen, id);
    asked.current = id;
    const outcome = await acknowledgeDisclosure(id);
    pendingRef.current = false;
    setPending(false);
    if (outcome === "ok") {
      announce(MOVED_ANNOUNCEMENT);
      return;
    }
    cancelFocus(id);
    const message = ERRORS[outcome];
    if (message) {
      setError({ id, message });
      announce(message);
    }
  }

  return (
    <div
      role="note"
      className={[styles.note, className].filter(Boolean).join(" ")}
      aria-labelledby={labelId}
      data-disclosure={note.id}
    >
      <span className={styles.icon} aria-hidden="true">
        <Icon name="info" size="sm" />
      </span>
      <div className={styles.body}>
        <p id={labelId} className={styles.label}>
          {note.label}
        </p>
        <p className={styles.text}>{note.text}</p>
        {shownError && (
          <p id={errorId} className={styles.error}>
            {shownError}
          </p>
        )}
        <Button
          variant="secondary"
          className={styles.understood}
          saving={pending}
          aria-describedby={shownError ? errorId : undefined}
          onClick={() => void understood(note.id)}
        >
          {pending ? SAVING_MESSAGE : shownError ? RETRY_LABEL : UNDERSTOOD_LABEL}
        </Button>
      </div>
    </div>
  );
}

type DisclosureInfoProps = {
  disclosures: ScreenDisclosures;
};

export function DisclosureInfo({ disclosures }: DisclosureInfoProps) {
  const { seen, screen } = disclosures;
  const [open, setOpen] = useState(false);
  const button = useRef<HTMLButtonElement>(null);
  const ids = useId();
  const seenKey = seen.map((item) => item.id).join(" ");

  // The note's ask: focus moves here once the acknowledged disclosure is behind the (i).
  useEffect(() => {
    if (focusAsk?.screen !== screen) return;
    if (!seenKey.split(" ").includes(focusAsk.id)) return;
    focusAsk = null;
    button.current?.focus();
  }, [screen, seenKey]);

  if (seen.length === 0) return null;
  const label = seen[0].label;
  const name = `${label}: ${seen.map((item) => item.title).join(", ")}`;
  const textId = (id: string) => `${ids}-${id}`;
  const describedBy = [...seen.map((item) => textId(item.id)), `${ids}-pointer`].join(" ");

  return (
    <>
      <button
        ref={button}
        type="button"
        className={styles.info}
        aria-haspopup="dialog"
        aria-label={name}
        data-disclosure-info={screen}
        onClick={() => setOpen(true)}
      >
        <Icon name="info" size="sm" />
      </button>
      <Sheet open={open} onClose={() => setOpen(false)} title={label} describedBy={describedBy}>
        <div className={styles.sheetBody}>
          {seen.map((item) =>
            seen.length > 1 ? (
              <section key={item.id} className={styles.sheetItem}>
                <h3 className={styles.sheetTitle}>{item.title}</h3>
                <p id={textId(item.id)}>{item.text}</p>
              </section>
            ) : (
              <p key={item.id} id={textId(item.id)}>
                {item.text}
              </p>
            ),
          )}
          <p id={`${ids}-pointer`} className={styles.pointer}>
            {ABOUT_POINTER}
          </p>
        </div>
        <div className={styles.sheetActions}>
          <Button variant="secondary" block onClick={() => setOpen(false)}>
            {UNDERSTOOD_LABEL}
          </Button>
        </div>
      </Sheet>
    </>
  );
}

type HeadingRowProps = {
  children: ReactNode;
  className?: string;
};

/** The heading and its (i), side by side; the (i) wraps under a long heading at 320px. */
export function HeadingRow({ children, className }: HeadingRowProps) {
  return <div className={[styles.row, className].filter(Boolean).join(" ")}>{children}</div>;
}
