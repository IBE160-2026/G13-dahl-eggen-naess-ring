"use client";

// Surface 02, «Lag bruker» (FR-1, UX-DR36; mockup V.opprett). The form, then the email check
// step (WCAG 3.3.7), then POST /api/account. The browser checks only `required` and
// `type=email`; every limit is the server's (AD-13). Confirming is single-flight and never
// retried (AD-18): after a lost response, one GET /api/game tells whether the user was made.
import Link from "next/link";
import { useRouter } from "next/navigation";
import { useEffect, useId, useRef, useState, type FormEvent, type ReactNode } from "react";
import { getGame, signUp, type ErrorEnvelope, type FieldCode } from "@/shared/api/client";
import { reset } from "@/shared/api/reset";
import { Button } from "@/shared/ui/Button/Button";
import { announce } from "@/shared/ui/LiveRegion/announce";
import { cancelEntryCheck } from "./entryCheckRequest";
import {
  EMAIL_IN_USE,
  RATE_LIMITED_MESSAGE,
  SIGN_UP_FIELDS,
  TRANSPORT_MESSAGE,
  fieldMessage,
  type SignUpField,
} from "./messages";
import { PrivacyShort } from "./PrivacyShort";
import styles from "./AccountForm.module.css";

type Values = { email: string; password: string; nickname: string; stayLoggedIn: boolean };
type FieldErrors = Partial<Record<SignUpField, FieldCode>>;
type FocusTarget = SignUpField | "check";

const EMPTY: Values = { email: "", password: "", nickname: "", stayLoggedIn: false };

function fieldErrorsOf(error: ErrorEnvelope): FieldErrors {
  const errors: FieldErrors = {};
  for (const { field, code } of error.fields ?? []) {
    if ((SIGN_UP_FIELDS as readonly string[]).includes(field)) {
      errors[field as SignUpField] ??= code;
    }
  }
  return errors;
}

export function SignUpForm() {
  const router = useRouter();
  const ids = useId();
  const [values, setValues] = useState<Values>(EMPTY);
  const [step, setStep] = useState<"form" | "check">("form");
  const [errors, setErrors] = useState<FieldErrors>({});
  const [notice, setNotice] = useState<string | null>(null);
  const [pending, setPending] = useState(false);
  const pendingRef = useRef(false);
  const [focus, setFocus] = useState<{ target: FocusTarget } | null>(null);

  const emailInput = useRef<HTMLInputElement>(null);
  const passwordInput = useRef<HTMLInputElement>(null);
  const nicknameInput = useRef<HTMLInputElement>(null);
  const checkHeading = useRef<HTMLHeadingElement>(null);

  // Focus moves after the step it targets has rendered.
  useEffect(() => {
    if (!focus) return;
    const targets = {
      check: checkHeading,
      email: emailInput,
      password: passwordInput,
      nickname: nicknameInput,
    };
    targets[focus.target].current?.focus();
  }, [focus]);

  const id = (name: string) => `${ids}-${name}`;

  function update<K extends keyof Values>(key: K, value: Values[K]) {
    setValues((current) => ({ ...current, [key]: value }));
  }

  function onContinue(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    // A submitted form wins over the entry check (AD-18).
    cancelEntryCheck();
    setErrors({});
    setNotice(null);
    setStep("check");
    setFocus({ target: "check" });
  }

  function onChangeEmail() {
    if (pendingRef.current) return;
    setNotice(null);
    setStep("form");
    setFocus({ target: "email" });
  }

  function finish() {
    pendingRef.current = false;
    setPending(false);
  }

  function showNotice(message: string) {
    setNotice(message);
    announce(message);
  }

  async function onConfirm() {
    if (pendingRef.current) return;
    pendingRef.current = true;
    setPending(true);
    setNotice(null);

    const result = await signUp({
      email: values.email,
      password: values.password,
      nickname: values.nickname,
      stay_logged_in: values.stayLoggedIn,
    });

    if (result.kind === "ok") {
      // Stays pending: the page is leaving, and a second press must send nothing.
      reset();
      router.replace("/hjem");
      return;
    }
    if (result.kind === "aborted") {
      finish();
      return;
    }
    if (result.kind === "transport") {
      // The user may have been made and only the answer lost: ask once, never re-send.
      const game = await getGame();
      if (game.kind === "ok") {
        reset();
        router.replace("/hjem");
        return;
      }
      finish();
      showNotice(TRANSPORT_MESSAGE);
      return;
    }

    finish();
    const fieldErrors = fieldErrorsOf(result.error);
    const first = SIGN_UP_FIELDS.find((field) => fieldErrors[field] !== undefined);
    if (first) {
      setErrors(fieldErrors);
      setStep("form");
      setFocus({ target: first });
      return;
    }
    showNotice(result.error.code === "rate_limited" ? RATE_LIMITED_MESSAGE : result.error.message);
  }

  function errorMessage(field: SignUpField): ReactNode {
    const code = errors[field];
    if (code === undefined) return null;
    if (field === "email" && code === "email_in_use") {
      return (
        <>
          {EMAIL_IN_USE.lead} <Link href={EMAIL_IN_USE.login.href}>{EMAIL_IN_USE.login.text}</Link>{" "}
          {EMAIL_IN_USE.between}{" "}
          <Link href={EMAIL_IN_USE.reset.href}>{EMAIL_IN_USE.reset.text}</Link>.
        </>
      );
    }
    return fieldMessage(field, code);
  }

  /** The props that tie a field to its hint and its error (the error after the hint). */
  function described(field: SignUpField, hint?: string) {
    const invalid = errors[field] !== undefined;
    const describedBy = [hint, invalid ? id(`${field}-error`) : undefined].filter(Boolean);
    return {
      "aria-invalid": invalid ? ("true" as const) : undefined,
      "aria-describedby": describedBy.length > 0 ? describedBy.join(" ") : undefined,
      className: invalid ? `${styles.input} ${styles.inputInvalid}` : styles.input,
    };
  }

  function fieldError(field: SignUpField) {
    if (errors[field] === undefined) return null;
    return (
      <p id={id(`${field}-error`)} className={styles.error}>
        {errorMessage(field)}
      </p>
    );
  }

  const nickname = values.nickname.trim();

  return (
    <div className={styles.layout}>
      {step === "form" ? (
        <form className={styles.form} method="post" onSubmit={onContinue}>
          {/* method="post": a click before the page has hydrated submits a plain form, and a
              GET would put what was typed, the password too, in the address (#204). */}
          <h1 tabIndex={-1}>Lag bruker</h1>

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
              value={values.email}
              onChange={(event) => update("email", event.target.value)}
              {...described("email")}
            />
            {fieldError("email")}
          </div>

          <div className={styles.field}>
            <label htmlFor={id("password")} className={styles.label}>
              Passord
            </label>
            <input
              ref={passwordInput}
              id={id("password")}
              name="password"
              type="password"
              autoComplete="new-password"
              required
              value={values.password}
              onChange={(event) => update("password", event.target.value)}
              {...described("password", id("password-hint"))}
            />
            <p id={id("password-hint")} className={styles.hint}>
              Minst 8 tegn.
            </p>
            {fieldError("password")}
          </div>

          <div className={styles.field}>
            <label htmlFor={id("nickname")} className={styles.label}>
              Hva skal vi kalle deg?
            </label>
            <input
              ref={nicknameInput}
              id={id("nickname")}
              name="nickname"
              type="text"
              autoComplete="nickname"
              required
              value={values.nickname}
              onChange={(event) => update("nickname", event.target.value)}
              {...described("nickname", id("nickname-hint"))}
            />
            <p id={id("nickname-hint")} className={styles.hint}>
              2–16 tegn. Trenger ikke være ditt ekte navn. Bare du ser det.
            </p>
            {fieldError("nickname")}
          </div>

          <label className={styles.check}>
            <input
              type="checkbox"
              name="stay_logged_in"
              checked={values.stayLoggedIn}
              onChange={(event) => update("stayLoggedIn", event.target.checked)}
            />
            Forbli innlogget på denne enheten
          </label>

          <PrivacyShort />

          <Button type="submit" variant="primary" block>
            Fortsett
          </Button>
          <p className={styles.meta}>
            <Link href="/logg-inn">Har du bruker? Logg inn</Link>
          </p>
        </form>
      ) : (
        <section className={styles.form} aria-labelledby={id("check-heading")}>
          <h1 id={id("check-heading")} ref={checkHeading} tabIndex={-1}>
            Sjekk at e-posten er riktig
          </h1>
          <p className={styles.mailBack}>{values.email.trim()}</p>
          <Button
            variant="primary"
            block
            aria-disabled={pending ? "true" : undefined}
            className={styles.pending}
            onClick={onConfirm}
          >
            Lag bruker
          </Button>
          <Button
            variant="secondary"
            block
            aria-disabled={pending ? "true" : undefined}
            className={styles.pending}
            onClick={onChangeEmail}
          >
            Endre e-post
          </Button>
          {notice && <p className={styles.notice}>{notice}</p>}
        </section>
      )}

      <div className={styles.preview} aria-hidden="true">
        <p className={styles.meta}>Slik ser det ut i spillet</p>
        <div className={styles.sender}>
          <span className={styles.avatar}>E</span>
          <b>Emma</b>
        </div>
        <p className={styles.bubble}>
          Hei <b>{nickname || "…"}</b>! Konsert lørdag? Billetten er 750 kr.
        </p>
      </div>
    </div>
  );
}
