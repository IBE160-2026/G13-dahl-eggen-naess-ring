"use client";

// Surface 03, «Logg inn» (FR-2, FR-5; mockup V.logginn). The browser checks only `required`
// and `type=email`; the server checks everything else (AD-13). Logging in is single-flight and
// never retried (AD-18): after a lost response, one GET /api/game tells whether it worked.
import Link from "next/link";
import { useRouter } from "next/navigation";
import { useEffect, useId, useRef, useState, type FormEvent } from "react";
import { getGame, logIn } from "@/shared/api/client";
import { reset } from "@/shared/api/reset";
import { Button } from "@/shared/ui/Button/Button";
import { announce } from "@/shared/ui/LiveRegion/announce";
import styles from "./AccountForm.module.css";
import { cancelEntryCheck } from "./entryCheckRequest";
import { LOGGED_OUT_ELSEWHERE, LOGIN_FAILED, LOGIN_PAUSED, TRANSPORT_MESSAGE } from "./messages";

type LogInFormProps = {
  /** `?utlogget=1`: the player was logged out (a 401 on a game route, or logout everywhere). */
  loggedOut?: boolean;
};

/** `failed` marks both fields (login_failed); `notice` is any other form-level message. */
type Problem = { kind: "failed" } | { kind: "notice"; message: string } | null;

export function LogInForm({ loggedOut = false }: LogInFormProps) {
  const router = useRouter();
  const ids = useId();
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [stayLoggedIn, setStayLoggedIn] = useState(false);
  const [problem, setProblem] = useState<Problem>(null);
  const [pending, setPending] = useState(false);
  const pendingRef = useRef(false);
  const [focusEmail, setFocusEmail] = useState<object | null>(null);
  const emailInput = useRef<HTMLInputElement>(null);

  useEffect(() => {
    if (focusEmail) emailInput.current?.focus();
  }, [focusEmail]);

  const id = (name: string) => `${ids}-${name}`;
  const problemId = id("problem");

  function finish() {
    pendingRef.current = false;
    setPending(false);
  }

  function done() {
    // Stays pending: the page is leaving, and a second press must send nothing. The game
    // opens on the recap for an active life (Story 4.3, FR-16).
    reset({ recap: true });
    router.replace("/hjem");
  }

  function showNotice(message: string) {
    setProblem({ kind: "notice", message });
    announce(message);
  }

  async function onSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (pendingRef.current) return;
    // A submitted form wins over the entry check (AD-18).
    cancelEntryCheck();
    pendingRef.current = true;
    setPending(true);
    setProblem(null);

    const result = await logIn({ email, password, stay_logged_in: stayLoggedIn });

    if (result.kind === "ok") {
      done();
      return;
    }
    if (result.kind === "aborted") {
      finish();
      return;
    }
    if (result.kind === "transport") {
      // The login may have worked and only the answer was lost: ask once, never re-send.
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
    if (result.error.code === "login_failed") {
      // Neither field is singled out: the message belongs to both (FR-2).
      setProblem({ kind: "failed" });
      setPassword("");
      setFocusEmail({});
      return;
    }
    showNotice(result.error.code === "rate_limited" ? LOGIN_PAUSED : result.error.message);
  }

  const failed = problem?.kind === "failed";
  const fieldProps = {
    "aria-invalid": failed ? ("true" as const) : undefined,
    "aria-describedby": failed ? problemId : undefined,
    className: failed ? `${styles.input} ${styles.inputInvalid}` : styles.input,
  };

  return (
    <div className={styles.form}>
      <h1 tabIndex={-1}>Logg inn</h1>
      {loggedOut && <p className={styles.banner}>{LOGGED_OUT_ELSEWHERE}</p>}

      <form className={styles.form} method="post" onSubmit={onSubmit}>
        {/* POST, so a click before hydration never puts what was typed in the address (#200). */}
        <div className={styles.field}>
          <label htmlFor={id("email")} className={styles.label}>
            E-post
          </label>
          <input
            ref={emailInput}
            id={id("email")}
            name="email"
            type="email"
            autoComplete="email"
            required
            value={email}
            onChange={(event) => setEmail(event.target.value)}
            {...fieldProps}
          />
        </div>

        <div className={styles.field}>
          <label htmlFor={id("password")} className={styles.label}>
            Passord
          </label>
          <input
            id={id("password")}
            name="password"
            type="password"
            autoComplete="current-password"
            required
            value={password}
            onChange={(event) => setPassword(event.target.value)}
            {...fieldProps}
          />
          {problem && (
            <p id={problemId} className={failed ? styles.error : styles.notice}>
              {failed ? LOGIN_FAILED : problem.message}
            </p>
          )}
        </div>

        <label className={styles.check}>
          <input
            type="checkbox"
            name="stay_logged_in"
            checked={stayLoggedIn}
            onChange={(event) => setStayLoggedIn(event.target.checked)}
          />
          Forbli innlogget på denne enheten
        </label>

        <Button
          type="submit"
          variant="primary"
          block
          aria-disabled={pending ? "true" : undefined}
          className={styles.pending}
        >
          Logg inn
        </Button>
        <div className={styles.links}>
          <p className={styles.meta}>
            <Link href="/glemt-passord">Glemt passordet?</Link>
          </p>
          <p className={styles.meta}>
            <Link href="/ny-bruker">Ny her? Lag bruker</Link>
          </p>
        </div>
      </form>
    </div>
  );
}
