"use client";

// Surface 17, «Banken» (FR-22, FR-45, UX-DR44; DESIGN «Account row», «Transaction row»,
// «Segmented»; EXPERIENCE «Amount entry»; Story 3.1). From the top: a round back link to
// Hjem below 768px, the h1, the accounts (Brukskonto, Sparekonto with its rate), the
// transfer, and the open month's transactions newest first. Every figure and game text
// comes from the view (AD-13); the labels here are UI chrome.
//
// The transfer: two toggle buttons pick the direction, then one field «Beløp å flytte»
// with «kr» and the engine's range as its hint, and «Flytt». It starts on the first
// direction that has money to move. When the view's `max` is below `min` no field opens:
// a locked «Flytt» shows with the engine's reason. The client checks only that a whole
// number is typed (`parseAmount`); nothing is sent otherwise. Sending is a money action
// with the Saving state: «Lagrer …», then «Prøver fortsatt …» with «Prøv igjen», and
// locked while offline; the direction toggles and the field are read-only meanwhile. On
// success the field clears (unless it no longer holds what was sent) and keeps focus, and
// the newest transaction is announced when it is this move, else «Pengene er flyttet.».
// On an amount refusal the field keeps what was typed and shows the code's text: the
// refused view's `range_error` for out of range, else the server's message; leaving the
// bank clears it, and a refusal that lands after the bank is gone is a chrome notice. A
// transfer is never a choice, so no result opens.
//
// Story 9.1: each transaction has its «Hvorfor?» under it, from the view's `explain` part,
// keyed by the row's engine id; the rows are keyed by it too, so a new row never moves an
// open explanation or the focus on its button.
import Link from "next/link";
import { useRouter } from "next/navigation";
import { useEffect, useRef, useState, type FormEvent } from "react";
import { whyForEntry } from "@/features/explain/why";
import type { PlayerView } from "@/shared/api/client";
import {
  AMOUNT_REFUSALS,
  dismissRefusal,
  holdAmountField,
  retryNow,
  sendAction,
  type PendingAction,
  type Refusal,
} from "@/shared/api/game";
import {
  LOGGED_OUT_HREF,
  MOVED_MESSAGE,
  SAVING_MESSAGE,
  STILL_TRYING_MESSAGE,
} from "@/shared/api/messages";
import { getSnapshot } from "@/shared/api/store";
import { AccountRow, accountListClass } from "@/shared/ui/AccountRow/AccountRow";
import { AmountField, parseAmount } from "@/shared/ui/AmountField/AmountField";
import { Button } from "@/shared/ui/Button/Button";
import { ChromeLine } from "@/shared/ui/ChromeLine/ChromeLine";
import { Icon, type IconName } from "@/shared/ui/Icon/Icon";
import { announce } from "@/shared/ui/LiveRegion/announce";
import { LockedButton } from "@/shared/ui/LockedButton/LockedButton";
import { OFFLINE_BAR_ID } from "@/shared/ui/OfflineBar/OfflineBar";
import { TransactionRow, transactionListClass } from "@/shared/ui/TransactionRow/TransactionRow";
import styles from "./Bank.module.css";

export const BANK_TITLE = "Banken";
export const BACK_LABEL = "Tilbake til Hjem";
export const MOVE_HEADING = "Flytt penger";
export const DIRECTION_LABEL = "Hvor skal pengene?";
export const AMOUNT_LABEL = "Beløp å flytte";
export const MOVE_LABEL = "Flytt";
export const ACCOUNTS_LABEL = "Kontoene dine";

type Account = "current" | "savings";

/** «Flytt», which reads «Lagrer …» while saving: it says why the toggles are locked. */
const SAVING_BUTTON_ID = "bank-move-button";

/** Each direction's toggle, by the account the money goes to. */
export const DIRECTION_LABELS: Record<Account, string> = {
  savings: "Til sparekontoen",
  current: "Til brukskontoen",
};

const ACCOUNT_ICONS: Record<Account, IconName> = { current: "wallet", savings: "piggy" };

type BankPart = NonNullable<PlayerView["bank"]>;
type Direction = BankPart["directions"][number];

type BankProps = {
  view: PlayerView;
  bank: BankPart;
  /** The open month's name, the transactions' heading. */
  monthName: string;
  pendingAction: PendingAction | null;
  offline: boolean;
  chrome: string | null;
  refusal: Refusal | null;
};

/** The first direction with money to move, else the first. */
function firstOpen(directions: Direction[]): Account {
  return (directions.find((d) => d.locked_reason === null) ?? directions[0]).source;
}

export function Bank({
  view,
  bank,
  monthName,
  pendingAction,
  offline,
  chrome,
  refusal,
}: BankProps) {
  const router = useRouter();
  const [source, setSource] = useState<Account>(() => firstOpen(bank.directions));
  const [value, setValue] = useState("");
  const [clientError, setClientError] = useState<string | null>(null);
  const field = useRef<HTMLInputElement>(null);
  const toggles = useRef<Partial<Record<Account, HTMLButtonElement | null>>>({});
  const saving = pendingAction !== null;
  const stillTrying = pendingAction?.stillTrying ?? false;
  const direction = bank.directions.find((d) => d.source === source) ?? bank.directions[0];
  const locked = direction.locked_reason;

  // An amount refusal belongs to this visit: leaving the bank drops it, and so does coming
  // back. While the bank is on screen an amount refusal goes to its field; a transfer still
  // saving when the player left is refused as a chrome notice. A later visit opens an
  // unmarked field.
  useEffect(() => {
    dismissRefusal();
    const release = holdAmountField();
    return () => {
      release();
      dismissRefusal();
    };
  }, []);

  const refused =
    refusal && AMOUNT_REFUSALS.has(refusal.code)
      ? refusal.code === "amount_out_of_range"
        ? direction.range_error
        : refusal.message
      : null;
  const error = clientError ?? refused;

  function pick(next: Account) {
    if (saving || next === source) return;
    setSource(next);
    setClientError(null);
    dismissRefusal();
  }

  /** Focus to the field, or to the direction's toggle when no field is open. A message
   *  linked to a field that already had focus is announced, since focus doesn't move. */
  function focusField(message?: string) {
    const input = field.current;
    if (input?.isConnected) {
      if (message && document.activeElement === input) announce(message);
      input.focus();
    } else {
      toggles.current[source]?.focus();
    }
  }

  async function move(event: FormEvent) {
    event.preventDefault();
    if (saving || offline || locked) return;
    const parsed = parseAmount(value);
    if (!parsed.ok) {
      setClientError(parsed.message);
      focusField(parsed.message);
      return;
    }
    setClientError(null);
    const sent = value;
    const outcome = await sendAction(
      { type: "transfer", source: direction.source, amount: parsed.amount },
      view,
    );
    if (outcome === "logged-out") {
      router.replace(LOGGED_OUT_HREF);
      return;
    }
    if (outcome === "sent") {
      setValue((now) => (now === sent ? "" : now));
      const newest = getSnapshot().envelope?.state.bank?.entries[0];
      // After the render that may have closed the field (nothing left to move).
      requestAnimationFrame(() => focusField());
      // The newest row is this move unless another device's came after it.
      const ours = newest?.key === "move" && newest.amount === parsed.amount;
      announce(ours ? `${newest.text}: ${newest.amount_text}` : MOVED_MESSAGE);
      return;
    }
    if (outcome === "refused") {
      const shown = getSnapshot().refusal;
      if (shown && AMOUNT_REFUSALS.has(shown.code)) {
        const after = getSnapshot().envelope?.state.bank?.directions.find(
          (d) => d.source === direction.source,
        );
        const message =
          shown.code === "amount_out_of_range" ? (after?.range_error ?? null) : shown.message;
        focusField(message ?? undefined);
      }
    }
  }

  return (
    <div className={styles.bank}>
      <div className={styles.head}>
        <Link href="/hjem" className={styles.back} aria-label={BACK_LABEL}>
          <Icon name="back" />
        </Link>
        <h1 tabIndex={-1}>{BANK_TITLE}</h1>
      </div>

      <section className={styles.card} aria-label={ACCOUNTS_LABEL}>
        <ul className={accountListClass}>
          {bank.accounts.map((account) => (
            <AccountRow
              key={account.key}
              icon={ACCOUNT_ICONS[account.key]}
              title={account.title}
              sub={account.sub}
              amount={account.amount_text}
            />
          ))}
        </ul>
      </section>

      <section className={styles.card} aria-labelledby="bank-move">
        <h2 id="bank-move" className={styles.heading}>
          {MOVE_HEADING}
        </h2>
        <div className={styles.segmented} role="group" aria-label={DIRECTION_LABEL}>
          {bank.directions.map((d) => (
            <button
              key={d.source}
              ref={(element) => {
                toggles.current[d.source] = element;
              }}
              type="button"
              className={styles.toggle}
              aria-pressed={d.source === source}
              aria-disabled={saving ? "true" : undefined}
              aria-describedby={saving ? SAVING_BUTTON_ID : undefined}
              onClick={() => pick(d.source)}
            >
              {DIRECTION_LABELS[d.target]}
            </button>
          ))}
        </div>
        {locked ? (
          <div className={styles.lockedMove}>
            <LockedButton variant="primary" block reason={locked}>
              {MOVE_LABEL}
            </LockedButton>
          </div>
        ) : (
          <form className={styles.form} noValidate onSubmit={(event) => void move(event)}>
            <AmountField
              label={AMOUNT_LABEL}
              value={value}
              onChange={setValue}
              hint={direction.range_hint}
              error={error}
              inputRef={field}
              readOnly={saving}
            />
            <Button
              id={SAVING_BUTTON_ID}
              type="submit"
              variant="primary"
              block
              saving={saving}
              locked={offline}
              aria-describedby={offline ? OFFLINE_BAR_ID : undefined}
            >
              {saving ? (stillTrying ? STILL_TRYING_MESSAGE : SAVING_MESSAGE) : MOVE_LABEL}
            </Button>
          </form>
        )}
        {(chrome || stillTrying) && (
          <ChromeLine className={styles.chromeGap} onRetry={stillTrying ? retryNow : undefined}>
            {chrome}
          </ChromeLine>
        )}
      </section>

      <section className={styles.card} aria-labelledby="bank-month">
        <h2 id="bank-month" className={styles.heading}>
          {monthName}
        </h2>
        {bank.entries.length > 0 ? (
          <ul className={`${transactionListClass} ${styles.entries}`}>
            {bank.entries.map((entry) => (
              <TransactionRow
                key={entry.id}
                entryKey={entry.key}
                text={entry.text}
                amount={entry.amount_text}
                why={whyForEntry(view, entry.id)}
              />
            ))}
          </ul>
        ) : (
          <p className={styles.empty}>{bank.entries_empty}</p>
        )}
      </section>
    </div>
  );
}
