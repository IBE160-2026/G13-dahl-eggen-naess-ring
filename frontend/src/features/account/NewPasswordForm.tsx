"use client";

// Surface 29, «Lag nytt passord» (FR-3, UX-DR45; not mocked, laid out as V.logginn). It reads
// the token from the link's fragment and strips the fragment from the address bar before
// anything else (AD-12). The link is checked only when the button is pressed, never on load,
// and the page fetches nothing before that. Saving is single-flight and never retried
// (AD-18): after a lost response, one GET /api/game tells whether it worked. No entry check.
// Known limitation (retro R12, #244, accepted 2026-12-06): on a device that was already logged
// in before it opened the link, the check can't tell. Logged in as someone else, it gets 200
// either way, so a reset that never landed reads as success; the old password still works and
// the player can reset again. Logged in as the same user, a reset that landed deleted that
// session, so the check gets 401 and the form shows the transport message although the new
// password works; «Prøv igjen» then meets `reset_link_invalid`. Only a reset that didn't land
// gets 200 there and reads as success. Each needs a logged-in device and a lost answer at once.
import Link from "next/link";
import { useRouter } from "next/navigation";
import { useEffect, useId, useRef, useState, type FormEvent } from "react";
import {
  completeReset,
  getGame,
  type ErrorEnvelope,
  type FieldCode,
  type ResetBy,
} from "@/shared/api/client";
import { reset } from "@/shared/api/reset";
import { Button } from "@/shared/ui/Button/Button";
import { announce } from "@/shared/ui/LiveRegion/announce";
import styles from "./AccountForm.module.css";
import {
  NEW_LINK,
  PASSWORD_CHANGED,
  RESET_LINK_GONE,
  RESET_LINK_INCOMPLETE,
  TRANSPORT_MESSAGE,
  fieldMessage,
} from "./messages";

/** The token in `#token=…`, or null when the fragment has none. */
export function tokenFromHash(hash: string): string | null {
  const token = new URLSearchParams(hash.replace(/^#/, "")).get("token");
  return token ? token : null;
}

function passwordCode(error: ErrorEnvelope): FieldCode | null {
  return error.fields?.find((field) => field.field === "password")?.code ?? null;
}

/** `undefined` until the fragment has been read in the browser. */
type Token = string | null | undefined;

export function NewPasswordForm() {
  const router = useRouter();
  const ids = useId();
  const [token, setToken] = useState<Token>(undefined);
  const [password, setPassword] = useState("");
  const [fieldError, setFieldError] = useState<FieldCode | null>(null);
  const [notice, setNotice] = useState<string | null>(null);
  const [gone, setGone] = useState<ResetBy | null>(null);
  const [pending, setPending] = useState(false);
  const pendingRef = useRef(false);
  const read = useRef(false);
  const [focus, setFocus] = useState<{ target: "password" | "gone" } | null>(null);
  const passwordInput = useRef<HTMLInputElement>(null);
  const goneMessage = useRef<HTMLParagraphElement>(null);

  // Read once, then strip the fragment so the token leaves the address bar and history.
  useEffect(() => {
    if (read.current) return;
    read.current = true;
    const { hash, pathname, search } = window.location;
    setToken(tokenFromHash(hash));
    if (hash) window.history.replaceState(window.history.state, "", pathname + search);
  }, []);

  useEffect(() => {
    if (!focus) return;
    (focus.target === "gone" ? goneMessage : passwordInput).current?.focus();
  }, [focus]);

  const id = (name: string) => `${ids}-${name}`;

  function finish() {
    pendingRef.current = false;
    setPending(false);
  }

  function done() {
    // Stays pending: the page is leaving, and a second press must send nothing. The game
    // opens on the recap for an active life (Story 4.3, FR-16).
    reset({ recap: true });
    announce(PASSWORD_CHANGED);
    router.replace("/hjem");
  }

  function showNotice(message: string) {
    setNotice(message);
    announce(message);
  }

  async function onSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (pendingRef.current || !token) return;
    pendingRef.current = true;
    setPending(true);
    setNotice(null);
    setFieldError(null);

    const result = await completeReset({ token, password });

    if (result.kind === "ok") {
      done();
      return;
    }
    if (result.kind === "aborted") {
      finish();
      return;
    }
    if (result.kind === "transport") {
      // The reset may have worked and only the answer was lost: ask once, never re-send.
      const game = await getGame();
      if (game.kind === "ok") {
        done();
        return;
      }
      finish();
      showNotice(TRANSPORT_MESSAGE);
      return;
    }

    finish();
    if (result.error.code === "reset_link_invalid") {
      setGone(result.error.reset_by ?? "email");
      setFocus({ target: "gone" });
      return;
    }
    const code = passwordCode(result.error);
    if (code) {
      setFieldError(code);
      setFocus({ target: "password" });
      return;
    }
    showNotice(result.error.message);
  }

  let body;
  if (token === undefined) {
    body = null;
  } else if (token === null) {
    body = <p>{RESET_LINK_INCOMPLETE}</p>;
  } else if (gone) {
    body = (
      <>
        <p ref={goneMessage} tabIndex={-1} className={styles.notice}>
          {RESET_LINK_GONE[gone]}
        </p>
        {gone === "email" && (
          <div className={styles.links}>
            <p className={styles.meta}>
              <Link href={NEW_LINK.href}>{NEW_LINK.text}</Link>
            </p>
          </div>
        )}
      </>
    );
  } else {
    const invalid = fieldError !== null;
    const describedBy = [id("password-hint"), invalid ? id("password-error") : undefined]
      .filter(Boolean)
      .join(" ");
    body = (
      <form className={styles.form} onSubmit={onSubmit}>
        <div className={styles.field}>
          <label htmlFor={id("password")} className={styles.label}>
            Nytt passord
          </label>
          <input
            ref={passwordInput}
            id={id("password")}
            name="password"
            type="password"
            autoComplete="new-password"
            required
            value={password}
            onChange={(event) => setPassword(event.target.value)}
            aria-invalid={invalid ? "true" : undefined}
            aria-describedby={describedBy}
            className={invalid ? `${styles.input} ${styles.inputInvalid}` : styles.input}
          />
          <p id={id("password-hint")} className={styles.hint}>
            Minst 8 tegn.
          </p>
          {invalid && (
            <p id={id("password-error")} className={styles.error}>
              {fieldMessage("password", fieldError)}
            </p>
          )}
          {notice && <p className={styles.notice}>{notice}</p>}
        </div>

        <Button
          type="submit"
          variant="primary"
          block
          aria-disabled={pending ? "true" : undefined}
          className={styles.pending}
        >
          Lagre passordet
        </Button>
      </form>
    );
  }

  return (
    <div className={styles.form}>
      <h1 tabIndex={-1}>Lag nytt passord</h1>
      {body}
    </div>
  );
}
