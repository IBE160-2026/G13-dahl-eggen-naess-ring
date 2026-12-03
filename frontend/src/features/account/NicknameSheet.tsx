"use client";

// The menu's «Kallenavn» sheet (FR-1, UX-DR33; mockup sheet `navn`). One field, prefilled with
// the current nickname, and «Lagre». The browser checks only `required`; every limit is the
// server's (AD-13), and its 422 shows the nickname's field message, as on sign-up. Saving is
// single-flight and never retried (AD-18): after a lost answer, one GET /api/game decides.
import { useEffect, useId, useRef, useState, type FormEvent } from "react";
import {
  changeNickname,
  getGame,
  type ApiResult,
  type ErrorEnvelope,
  type FieldCode,
  type GameApiResult,
  type GameErrorEnvelope,
} from "@/shared/api/client";
import { Button } from "@/shared/ui/Button/Button";
import { announce } from "@/shared/ui/LiveRegion/announce";
import { Sheet } from "@/shared/ui/Sheet/Sheet";
import { TRANSPORT_MESSAGE, WAITING_FOR_ANSWER, fieldMessage } from "./messages";
import styles from "./AccountForm.module.css";

type NicknameSheetProps = {
  open: boolean;
  /** The nickname GET /api/game reported; the field starts with it. */
  nickname: string;
  onClose: () => void;
  /** The change is stored. `saved` is what the server stores for the typed value; `game` is
   *  the GET /api/game that showed it, if one already did. */
  onSaved: (saved: string, game: GameApiResult | null) => void;
  /** A 401: the session is gone. */
  onLoggedOut: () => void;
};

function isNotLoggedIn(result: ApiResult<unknown, ErrorEnvelope | GameErrorEnvelope>): boolean {
  return result.kind === "refused" && result.status === 401;
}

/** What the server stores for a typed nickname: NFC, then trimmed (FR-1). Used only to tell
 *  whether a lost save went through, never to check the nickname. */
function stored(typed: string): string {
  return typed.normalize("NFC").trim();
}

export function NicknameSheet({
  open,
  nickname,
  onClose,
  onSaved,
  onLoggedOut,
}: NicknameSheetProps) {
  const ids = useId();
  const [value, setValue] = useState(nickname);
  const [error, setError] = useState<FieldCode | null>(null);
  const [notice, setNotice] = useState<string | null>(null);
  const [pending, setPending] = useState(false);
  const pendingRef = useRef(false);
  const [focusField, setFocusField] = useState(0);
  const input = useRef<HTMLInputElement>(null);
  // Whether the sheet is open when an answer arrives, not when the save was sent.
  const openRef = useRef(open);
  useEffect(() => {
    openRef.current = open;
  }, [open]);

  // Each opening starts from the current nickname, unless a save is still out.
  const [wasOpen, setWasOpen] = useState(open);
  if (open !== wasOpen) {
    setWasOpen(open);
    if (open && !pending) {
      setValue(nickname);
      setError(null);
      setNotice(null);
    }
  }

  useEffect(() => {
    if (focusField > 0) input.current?.focus();
  }, [focusField]);

  const id = (name: string) => `${ids}-${name}`;
  // The status line (#210): only in the open sheet, while a request is out.
  const waiting = open && pending;

  function finish() {
    pendingRef.current = false;
    setPending(false);
  }

  function showNotice(message: string) {
    setNotice(message);
    announce(message);
  }

  async function onSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (pendingRef.current) return;
    pendingRef.current = true;
    setPending(true);
    setError(null);
    setNotice(null);

    const typed = value;
    const result = await changeNickname({ nickname: typed });

    if (result.kind === "ok") {
      finish();
      onSaved(stored(typed), null);
      return;
    }
    if (result.kind === "aborted") {
      finish();
      return;
    }
    if (isNotLoggedIn(result)) {
      // Stays pending: the page is leaving.
      onLoggedOut();
      return;
    }
    if (result.kind === "transport") {
      // The change may have been stored and only the answer lost: ask once, never re-send.
      const game = await getGame();
      if (game.kind === "aborted") {
        // reset() ran during the check: the page is leaving.
        finish();
        return;
      }
      if (game.kind === "ok" && game.data.state.nickname === stored(typed)) {
        finish();
        onSaved(stored(typed), game);
        return;
      }
      if (isNotLoggedIn(game)) {
        onLoggedOut();
        return;
      }
      finish();
      showNotice(TRANSPORT_MESSAGE);
      return;
    }

    finish();
    const field = result.error.fields?.find((item) => item.field === "nickname");
    if (result.status === 422 && field) {
      setError(field.code);
      setFocusField((count) => count + 1);
      // With the sheet open, focus reads the message through aria-describedby. Announce it
      // only if the sheet was closed while the save was out, so it isn't heard twice.
      if (!openRef.current) announce(fieldMessage("nickname", field.code));
      return;
    }
    showNotice(result.error.message);
  }

  const invalid = error !== null;
  const describedBy = [id("hint"), invalid ? id("error") : undefined].filter(Boolean).join(" ");

  return (
    <Sheet open={open} onClose={onClose} title="Kallenavn">
      <form className={styles.sheetForm} onSubmit={onSubmit}>
        <div className={styles.field}>
          <label htmlFor={id("nickname")} className={styles.label}>
            Hva skal vi kalle deg?
          </label>
          <input
            ref={input}
            id={id("nickname")}
            name="nickname"
            type="text"
            autoComplete="nickname"
            required
            value={value}
            onChange={(event) => setValue(event.target.value)}
            aria-invalid={invalid ? "true" : undefined}
            aria-describedby={describedBy}
            className={invalid ? `${styles.input} ${styles.inputInvalid}` : styles.input}
          />
          <p id={id("hint")} className={styles.hint}>
            2–16 tegn. Bare du ser det.
          </p>
          {invalid && (
            <p id={id("error")} className={styles.error}>
              {fieldMessage("nickname", error)}
            </p>
          )}
        </div>
        {notice && <p className={styles.notice}>{notice}</p>}
        <Button
          type="submit"
          variant="primary"
          block
          className={styles.pending}
          aria-disabled={pending ? "true" : undefined}
          aria-describedby={waiting ? id("status") : undefined}
        >
          Lagre
        </Button>
        {waiting && (
          <p id={id("status")} className={styles.meta}>
            {WAITING_FOR_ANSWER}
          </p>
        )}
      </form>
    </Sheet>
  );
}
