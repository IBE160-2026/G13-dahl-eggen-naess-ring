"use client";

// The menu's «Endre passord» sheet (FR-4, UX-DR33; mockup sheet `passord`): the current
// password, the new one, the hint, «Endre passord» and «Avbryt». The browser checks only
// `required`; both passwords are the server's to check (AD-13). The change shares the menu's
// one flight with the logouts and the deletion and is never retried by itself (AD-18). No GET
// can tell whether a lost change went through, so a lost answer only shows the transport
// message, with the fields kept. A success replaces this device's session, so a retry after
// a lost success finds the old cookie gone and gets the 401's login screen.
import { useEffect, useId, useRef, useState, type FormEvent } from "react";
import { changePassword } from "@/shared/api/client";
import { Button } from "@/shared/ui/Button/Button";
import { announce } from "@/shared/ui/LiveRegion/announce";
import { Sheet } from "@/shared/ui/Sheet/Sheet";
import { TRANSPORT_MESSAGE, WAITING_FOR_ANSWER, WRONG_PASSWORD, fieldMessage } from "./messages";
import styles from "./AccountForm.module.css";

type Field = "current_password" | "new_password";

/** The form's order: the first field with an error gets focus. */
const FIELDS: readonly Field[] = ["current_password", "new_password"];

type Errors = Partial<Record<Field, string>>;

type ChangePasswordSheetProps = {
  open: boolean;
  onClose: () => void;
  /** Whether a menu flight is pending: the submit shows locked. */
  locked: boolean;
  /** Claims the menu's one flight; false while a logout, a deletion or a change is pending. */
  claim: () => boolean;
  /** Frees the flight again. */
  release: () => void;
  /** The password is changed: close the sheet and say so. */
  onChanged: () => void;
  /** A 401: the session is gone. */
  onLoggedOut: () => void;
};

function isField(name: string): name is Field {
  return (FIELDS as readonly string[]).includes(name);
}

export function ChangePasswordSheet({
  open,
  onClose,
  locked,
  claim,
  release,
  onChanged,
  onLoggedOut,
}: ChangePasswordSheetProps) {
  const ids = useId();
  const [values, setValues] = useState<Record<Field, string>>({
    current_password: "",
    new_password: "",
  });
  const [errors, setErrors] = useState<Errors>({});
  const [notice, setNotice] = useState<string | null>(null);
  const [focus, setFocus] = useState<{ field: Field } | null>(null);
  const inputs = useRef<Partial<Record<Field, HTMLInputElement | null>>>({});
  // Whether the sheet is open when an answer arrives, not when the change was sent.
  const openRef = useRef(open);
  useEffect(() => {
    openRef.current = open;
  }, [open]);

  // Each opening starts with empty fields, no errors and no notice.
  const [wasOpen, setWasOpen] = useState(open);
  if (open !== wasOpen) {
    setWasOpen(open);
    if (open) {
      setValues({ current_password: "", new_password: "" });
      setErrors({});
      setNotice(null);
    }
  }

  useEffect(() => {
    if (focus) inputs.current[focus.field]?.focus();
  }, [focus]);

  const id = (name: string) => `${ids}-${name}`;
  // The status line (#210): only in the open sheet, while a request is out.
  const waiting = open && locked;

  function showNotice(message: string) {
    setNotice(message);
    announce(message);
  }

  /** Field errors go on their fields, focus on the first. With the sheet open, focus reads
   *  the message through aria-describedby; announce them only if it was closed meanwhile. */
  function showErrors(found: Errors) {
    setErrors(found);
    const first = FIELDS.find((field) => found[field] !== undefined);
    if (first) setFocus({ field: first });
    if (!openRef.current) {
      for (const field of FIELDS) {
        const message = found[field];
        if (message !== undefined) announce(message);
      }
    }
  }

  async function onSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!claim()) return;
    setErrors({});
    setNotice(null);

    const result = await changePassword({ ...values });

    if (result.kind === "ok") {
      release();
      setValues({ current_password: "", new_password: "" });
      onChanged();
      return;
    }
    if (result.kind === "aborted") {
      release();
      return;
    }
    if (result.kind === "refused" && result.status === 401) {
      // Stays claimed: the page is leaving.
      onLoggedOut();
      return;
    }
    release();
    if (result.kind === "transport") {
      // The change may have gone through and only the answer been lost: never re-sent.
      showNotice(TRANSPORT_MESSAGE);
      return;
    }

    const fields = result.error.fields ?? [];
    if (result.status === 403) {
      const wrong = fields.find(
        (item) => item.field === "current_password" && item.code === "wrong_password",
      );
      if (wrong) {
        showErrors({ current_password: WRONG_PASSWORD });
        return;
      }
    }
    if (result.status === 422) {
      const found: Errors = {};
      for (const item of fields) {
        if (isField(item.field) && found[item.field] === undefined) {
          found[item.field] = fieldMessage("password", item.code);
        }
      }
      if (Object.keys(found).length > 0) {
        showErrors(found);
        return;
      }
    }
    showNotice(result.error.message);
  }

  function input(field: Field, label: string, autoComplete: string, hint?: string) {
    const error = errors[field];
    const describedBy = [
      hint ? id(`${field}-hint`) : undefined,
      error ? id(`${field}-error`) : undefined,
    ]
      .filter(Boolean)
      .join(" ");
    return (
      <div className={styles.field}>
        <label htmlFor={id(field)} className={styles.label}>
          {label}
        </label>
        <input
          ref={(element) => {
            inputs.current[field] = element;
          }}
          id={id(field)}
          name={field}
          type="password"
          autoComplete={autoComplete}
          required
          value={values[field]}
          onChange={(event) => {
            const value = event.target.value;
            setValues((current) => ({ ...current, [field]: value }));
          }}
          aria-invalid={error ? "true" : undefined}
          aria-describedby={describedBy || undefined}
          className={error ? `${styles.input} ${styles.inputInvalid}` : styles.input}
        />
        {hint && (
          <p id={id(`${field}-hint`)} className={styles.hint}>
            {hint}
          </p>
        )}
        {error && (
          <p id={id(`${field}-error`)} className={styles.error}>
            {error}
          </p>
        )}
      </div>
    );
  }

  return (
    <Sheet open={open} onClose={onClose} title="Endre passord">
      <form className={styles.sheetForm} onSubmit={onSubmit}>
        {input("current_password", "Passordet du har nå", "current-password")}
        {input(
          "new_password",
          "Nytt passord",
          "new-password",
          "Minst 8 tegn. Andre enheter logges ut.",
        )}
        {notice && <p className={styles.notice}>{notice}</p>}
        <div className={styles.ask}>
          <Button
            type="submit"
            variant="primary"
            block
            className={styles.pending}
            aria-disabled={locked ? "true" : undefined}
            aria-describedby={waiting ? id("status") : undefined}
          >
            Endre passord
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
