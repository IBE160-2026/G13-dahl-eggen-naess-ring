"use client";

// The menu's «Slett bruker» sheet (FR-44, UX-DR33; mockup sheet `slett`): the confirmation
// text, the current password and the danger «Slett bruker». The browser checks only
// `required`; the password is the server's to check. Deleting is single-flight with the menu's
// logouts and never retried by itself (AD-18). After a lost answer one GET /api/game decides:
// a 401 means the user is gone (`/`, no message); otherwise the sheet says so and the submit
// reads «Prøv igjen» for as long as the menu is mounted. A 200 there shows the user was not
// deleted when it was checked, so a later 401 is an ordinary logout; only a check that couldn't
// decide (transport or another refusal) lets the next attempt's 401 count as «deleted» (retro R1,
// #244). Accepted: a delete that commits on the server after the 200 is then shown as a logout.
import { useEffect, useId, useRef, useState, type FormEvent } from "react";
import {
  deleteAccount,
  getGame,
  type ApiResult,
  type ErrorEnvelope,
  type GameErrorEnvelope,
} from "@/shared/api/client";
import { Button } from "@/shared/ui/Button/Button";
import { announce } from "@/shared/ui/LiveRegion/announce";
import { Sheet } from "@/shared/ui/Sheet/Sheet";
import {
  ACCOUNT_DELETED,
  LOGGED_OUT_HREF,
  TRANSPORT_MESSAGE,
  WAITING_FOR_ANSWER,
  WRONG_PASSWORD,
} from "./messages";
import styles from "./AccountForm.module.css";

type DeleteAccountSheetProps = {
  open: boolean;
  onClose: () => void;
  /** Whether a menu flight is pending: the submit shows locked. */
  locked: boolean;
  /** Claims the menu's one flight; false while a logout, a deletion or a change is pending. */
  claim: () => boolean;
  /** Frees the flight again. */
  release: () => void;
  /** The session is gone (deleted, or never there): reset() and leave for `href`. */
  onGone: (href: string) => void;
};

function isNotLoggedIn(result: ApiResult<unknown, ErrorEnvelope | GameErrorEnvelope>): boolean {
  return result.kind === "refused" && result.status === 401;
}

export function DeleteAccountSheet({
  open,
  onClose,
  locked,
  claim,
  release,
  onGone,
}: DeleteAccountSheetProps) {
  const ids = useId();
  const [password, setPassword] = useState("");
  const [wrong, setWrong] = useState(false);
  const [notice, setNotice] = useState<string | null>(null);
  // After a transport failure (AD-18): `lost` makes the submit say «Prøv igjen» for as long as
  // the menu is mounted; `previousLost` holds only while the very previous attempt in this sheet
  // was that failure and its check couldn't decide, since only then does a 401 mean that attempt
  // deleted the user. A check that got 200 showed the user was still there at that moment.
  const [lost, setLost] = useState(false);
  const previousLost = useRef(false);
  const [focusField, setFocusField] = useState(0);
  const input = useRef<HTMLInputElement>(null);
  // Whether the sheet is open when an answer arrives, not when the delete was sent.
  const openRef = useRef(open);
  useEffect(() => {
    openRef.current = open;
  }, [open]);

  // Each opening starts with an empty field, no field error and no notice; only the transport
  // failure's message stays, with «Prøv igjen». A later refusal's notice is cleared like any.
  const [wasOpen, setWasOpen] = useState(open);
  if (open !== wasOpen) {
    setWasOpen(open);
    if (open && !locked) {
      setPassword("");
      setWrong(false);
      if (notice !== TRANSPORT_MESSAGE) setNotice(null);
    }
  }

  useEffect(() => {
    if (focusField > 0) input.current?.focus();
  }, [focusField]);

  const id = (name: string) => `${ids}-${name}`;
  // The status line (#210): only in the open sheet, while a request is out.
  const waiting = open && locked;

  function showNotice(message: string) {
    setNotice(message);
    announce(message);
  }

  async function onSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!claim()) return;
    setWrong(false);
    setNotice(null);
    const afterLoss = previousLost.current;
    previousLost.current = false;

    const result = await deleteAccount({ password });

    if (result.kind === "ok") {
      // Stays claimed: the page is leaving, and a second press must send nothing. The root
      // layout's live region outlives the navigation, so the confirmation is read on `/`.
      // It goes after onGone: its reset() empties the region (Story 2.10).
      onGone("/");
      announce(ACCOUNT_DELETED);
      return;
    }
    if (result.kind === "aborted") {
      previousLost.current = afterLoss;
      release();
      return;
    }
    if (isNotLoggedIn(result)) {
      // After a lost delete whose check couldn't decide, a 401 means that delete went through:
      // no message (AD-18). After a check that got 200 it is an ordinary logout.
      onGone(afterLoss ? "/" : LOGGED_OUT_HREF);
      return;
    }
    if (result.kind === "transport") {
      // The user may be deleted and only the answer lost: ask once, never re-send.
      const game = await getGame();
      if (game.kind === "aborted") {
        release();
        return;
      }
      if (isNotLoggedIn(game)) {
        onGone("/");
        return;
      }
      release();
      // A 200 shows the user was still there: a later 401 is a logout, not this delete (a
      // delete that commits after the check reads as a logout too, accepted in #244).
      previousLost.current = game.kind !== "ok";
      setLost(true);
      showNotice(TRANSPORT_MESSAGE);
      return;
    }

    release();
    const field = result.error.fields?.find((item) => item.field === "password");
    if (result.status === 403 && field?.code === "wrong_password") {
      setWrong(true);
      setFocusField((count) => count + 1);
      // With the sheet open, focus reads the message through aria-describedby. Announce it
      // only if the sheet was closed while the delete was out, so it isn't heard twice.
      if (!openRef.current) announce(WRONG_PASSWORD);
      return;
    }
    showNotice(result.error.message);
  }

  return (
    <Sheet open={open} onClose={onClose} title="Slette brukeren?" describedBy={id("warning")}>
      <form className={styles.sheetForm} onSubmit={onSubmit}>
        <p id={id("warning")}>E-posten og hele spillet ditt slettes. Det kan ikke angres.</p>
        <div className={styles.field}>
          <label htmlFor={id("password")} className={styles.label}>
            Passordet ditt
          </label>
          <input
            ref={input}
            id={id("password")}
            name="password"
            type="password"
            autoComplete="current-password"
            required
            value={password}
            onChange={(event) => setPassword(event.target.value)}
            aria-invalid={wrong ? "true" : undefined}
            aria-describedby={wrong ? id("error") : undefined}
            className={wrong ? `${styles.input} ${styles.inputInvalid}` : styles.input}
          />
          {wrong && (
            <p id={id("error")} className={styles.error}>
              {WRONG_PASSWORD}
            </p>
          )}
        </div>
        {notice && <p className={styles.notice}>{notice}</p>}
        <div className={styles.ask}>
          <Button
            type="submit"
            variant="danger"
            block
            className={styles.pending}
            aria-disabled={locked ? "true" : undefined}
            aria-describedby={waiting ? id("status") : undefined}
          >
            {lost ? "Prøv igjen" : "Slett bruker"}
          </Button>
          <Button variant="secondary" block onClick={onClose}>
            Avbryt
          </Button>
        </div>
        {waiting && (
          <p id={id("status")} className={styles.meta}>
            {WAITING_FOR_ANSWER}
          </p>
        )}
      </form>
    </Sheet>
  );
}
