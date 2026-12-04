"use client";

// Surface 04, «Glemt passordet?» (FR-3, NFR-11; mockup V.glemt). The answer is the same for
// every address, so the form always gives way to the «Reset requested» text that the
// response's `reset_by` picks (AD-11). The browser checks only `required` and `type=email`.
// Sending is single-flight and never retried (AD-18). No entry check: a logged-in player may
// ask for a link too.
import Link from "next/link";
import { useEffect, useId, useRef, useState, type FormEvent } from "react";
import { requestReset, type ResetBy } from "@/shared/api/client";
import { Button } from "@/shared/ui/Button/Button";
import { announce } from "@/shared/ui/LiveRegion/announce";
import styles from "./AccountForm.module.css";
import { RESET_REQUESTED, TRANSPORT_MESSAGE } from "./messages";

export function ForgotPasswordForm() {
  const ids = useId();
  const [email, setEmail] = useState("");
  const [notice, setNotice] = useState<string | null>(null);
  const [sent, setSent] = useState<ResetBy | null>(null);
  const [pending, setPending] = useState(false);
  const pendingRef = useRef(false);
  const sentHeading = useRef<HTMLHeadingElement>(null);

  // Focus moves to the answer's heading once it has rendered.
  useEffect(() => {
    if (sent) sentHeading.current?.focus();
  }, [sent]);

  const id = (name: string) => `${ids}-${name}`;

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
    setNotice(null);

    const result = await requestReset({ email });

    finish();
    if (result.kind === "ok") {
      setSent(result.data.reset_by);
      return;
    }
    if (result.kind === "aborted") return;
    showNotice(result.kind === "transport" ? TRANSPORT_MESSAGE : result.error.message);
  }

  if (sent) {
    const copy = RESET_REQUESTED[sent];
    return (
      <div className={styles.form}>
        <h1 ref={sentHeading} tabIndex={-1}>
          {copy.heading}
        </h1>
        <p className={styles.lead}>{copy.text}</p>
        <Button href="/logg-inn" variant="secondary" block>
          Til innlogging
        </Button>
      </div>
    );
  }

  return (
    <form className={styles.form} method="post" onSubmit={onSubmit}>
      {/* POST, so a click before hydration never puts what was typed in the address (#200). */}
      <h1 tabIndex={-1}>Glemt passordet?</h1>

      <div className={styles.field}>
        <label htmlFor={id("email")} className={styles.label}>
          E-post
        </label>
        <input
          id={id("email")}
          name="email"
          type="email"
          autoComplete="email"
          required
          value={email}
          onChange={(event) => setEmail(event.target.value)}
          className={styles.input}
        />
        {notice && <p className={styles.notice}>{notice}</p>}
      </div>

      <Button
        type="submit"
        variant="primary"
        block
        aria-disabled={pending ? "true" : undefined}
        className={styles.pending}
      >
        Send lenke
      </Button>
      <div className={styles.links}>
        <p className={styles.meta}>
          <Link href="/logg-inn">Tilbake til innlogging</Link>
        </p>
      </div>
    </form>
  );
}
