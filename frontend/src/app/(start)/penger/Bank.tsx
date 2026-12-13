"use client";

// Surface 17, «Banken» (FR-22, FR-45, UX-DR44; DESIGN «Account row», «Transaction row»,
// «Segmented»; EXPERIENCE «Amount entry»; Stories 3.1 and 3.2). From the top: a round back
// link to Hjem below 768px, the h1, the accounts (Brukskonto, Sparekonto with its rate, and
// the BSU once a deposit opened it) with «Ta ut hele BSU-en» under them, the transfer, and
// the open month's transactions newest first. Every figure and game text comes from the
// view (AD-13); the labels here are UI chrome.
//
// The transfer: toggle buttons pick the direction (each by the view's `id`, sending its
// `kind`: a transfer, or a BSU deposit for «Til BSU»), then one field «Beløp å flytte»
// with «kr» and the engine's range as its hint, and «Flytt». It starts on the first
// direction that has money to move. When the view gives a direction a `locked_reason` no
// field opens: a locked «Flytt» shows with the engine's reason. The client checks only that a whole
// number is typed (`parseAmount`); nothing is sent otherwise. Sending is a money action
// with the Saving state: «Lagrer …», then «Prøver fortsatt …» with «Prøv igjen», and
// locked while offline; the direction toggles and the field are read-only meanwhile. On
// success the field clears (unless it no longer holds what was sent) and keeps focus, and
// the newest transaction is announced when it is this move, else «Pengene er flyttet.»; a
// BSU deposit cut to the year's cap announces the engine's note instead (worked example 14).
// On an amount refusal the field keeps what was typed and shows the code's text: the
// refused view's `range_error` for out of range, else the server's message; leaving the
// bank clears it, and a refusal that lands after the bank is gone is a chrome notice. A
// transfer is never a choice, so no result opens.
//
// «Ta ut hele BSU-en» (Story 3.2) shows while the BSU is open, locked like «Flytt»
// (offline, while saving, a finished life or the setup). It opens the confirm sheet; on
// success the sheet closes, focus goes to the accounts' heading and «BSU-en er tatt ut: X»
// is announced from the newest `from_bsu` row. Every other answer (a refusal, a save the
// server gave up, a game changed on another device) closes the sheet too, since its message
// is the chrome line behind it.
//
// Story 9.1: each transaction has its «Hvorfor?» under it, from the view's `explain` part,
// keyed by the row's engine id; the rows are keyed by it too, so a new row never moves an
// open explanation or the focus on its button. Story 9.2: a row whose own cause traces back
// to an earlier choice has its compact «Tidligere valg» note from the same part.
//
// Story 3.3: after the transfer, «Hvor mye bruker du i måneden?» (`SpendingLevels`) and the
// running everyday costs with «Stopp» (`EverydayCosts`), both locked like «Flytt».
//
// Story 3.6: the life goal's progress (`LifeGoal`) right after the accounts card, when the
// view has one.
//
// Story 5.4: «Kan kjøpes eller selges» (`OpenOptions`) after the everyday costs, from the
// view's `phone.options`, locked like «Flytt». Story 8.3 adds the moped's rows and the moped
// owned with «Selg» and its sheet, from the view's `belongings` part; while the sale saves,
// its confirm button says why the bank's controls are locked. A slow action that has its own
// «Prøv igjen» has the only one: the transfer leaves out its own for a BSU withdrawal while
// the BSU sheet is open (#504), a sale while the sell sheet is open (#458) and a car send (the
// car's pill). A withdrawal or a sale whose sheet is closed (offline, or after coming back to
// the bank) keeps the transfer's.
//
// Story 7.1: the credit card (`credit`'s `CardPanel`) right after the accounts: its offer
// from 18, then the card panel. The card's amount refusals show at its own fields, so the
// transfer's field shows an amount refusal only when «Flytt» sent the refused action.
// Story 7.4: the family loan (`FamilyLoanPanel`) after the card, while a loan from family
// runs: what is left, the next instalment, and «Betal ned lånet» (`pay_family_loan`).
// Story 7.3: the consumer loan (`LoanPanel`) after the family loan, from 18: what the player
// can borrow and the loan sheet («Se hva et lån koster»), or the loan running with «Betal ned
// lånet» (`pay_loan`).
// Story 7.8: the payment plan (`PaymentPlanPanel`) after the consumer loan, while a plan from
// a crisis month runs: what is left, the next instalment, and «Betal ned planen»
// (`pay_payment_plan`).
// Story 9.3: the bank's «Forenklet» disclosures (the rates, the BSU, the automatic transfer,
// a negative balance, the first wage and tax), one note at a time under the h1, then behind
// the (i) beside it.
//
// Story 9.4: «Hva kommer neste måned» (`UpcomingCosts`, the `explain` part's next-month costs)
// after `credit`'s panels (the card, then Story 7.4's family loan), a closed row that opens in
// place.
// Story 8.5: the parents' car (`belongings`' `CarPanel`) after «Kan kjøpes eller selges»
// while the car licence is held, with «Lån bilen» / «Slutt å låne» (`borrow_car`, from next
// month); while it saves, its pill says why the bank's controls are locked.
// Story 7.5: the crisis check (`CrisisBand`, UX-DR26) on top, under the heading row: the
// engine's status after the planned payments, «Ingen krise på vei» or what would start a
// crisis month. Paying what is overdue on the card moves focus to it.
import Link from "next/link";
import { useRouter } from "next/navigation";
import { useEffect, useRef, useState, type FormEvent } from "react";
import { CardPanel } from "@/features/credit/CardPanel";
import { CrisisBand } from "@/features/credit/CrisisBand";
import { FamilyLoanPanel } from "@/features/credit/FamilyLoanPanel";
import { LoanPanel } from "@/features/credit/LoanPanel";
import { PaymentPlanPanel } from "@/features/credit/PaymentPlanPanel";
import { disclosuresFor } from "@/features/explain/disclosures";
import { SavingsPanel } from "@/features/explain/SavingsPanel";
import { UpcomingCosts } from "@/features/explain/UpcomingCosts";
import { earlierForEntry, whyForEntry } from "@/features/explain/why";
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
import { getSnapshot, type PageSession } from "@/shared/api/store";
import { CAR_BUTTON_ID, CarPanel } from "@/features/belongings/CarPanel";
import { SELL_BUTTON_ID } from "@/features/belongings/OwnedMoped";
import { AccountRow, accountListClass } from "@/shared/ui/AccountRow/AccountRow";
import { AmountField, parseAmount } from "@/shared/ui/AmountField/AmountField";
import { Button } from "@/shared/ui/Button/Button";
import { ChromeLine } from "@/shared/ui/ChromeLine/ChromeLine";
import { DisclosureInfo, DisclosureNote, HeadingRow } from "@/shared/ui/Disclosure/Disclosure";
import { Icon, type IconName } from "@/shared/ui/Icon/Icon";
import { announce } from "@/shared/ui/LiveRegion/announce";
import { LockedButton } from "@/shared/ui/LockedButton/LockedButton";
import { OFFLINE_BAR_ID } from "@/shared/ui/OfflineBar/OfflineBar";
import { TransactionRow, transactionListClass } from "@/shared/ui/TransactionRow/TransactionRow";
import styles from "./Bank.module.css";
import { BsuWithdrawSheet, WITHDRAW_BUTTON_ID, WITHDRAW_LABEL } from "./BsuWithdrawSheet";
import { EverydayCosts } from "./EverydayCosts";
import { LifeGoal } from "./LifeGoal";
import { OpenOptions } from "./OpenOptions";
import { SpendingLevels } from "./Spending";

export const BANK_TITLE = "Banken";
export const BACK_LABEL = "Tilbake til Hjem";
export const MOVE_HEADING = "Flytt penger";
export const DIRECTION_LABEL = "Hvor skal pengene?";
export const AMOUNT_LABEL = "Beløp å flytte";
export const MOVE_LABEL = "Flytt";
export const ACCOUNTS_LABEL = "Kontoene dine";
/** Announced after a withdrawal, before the payout row's amount. */
export const WITHDRAWN_MESSAGE = "BSU-en er tatt ut";

type BankPart = NonNullable<PlayerView["bank"]>;
type Direction = BankPart["directions"][number];
type DirectionId = Direction["id"];
type Account = BankPart["accounts"][number]["key"];

/** «Flytt», which reads «Lagrer …» while saving: it says why the toggles are locked. */
const SAVING_BUTTON_ID = "bank-move-button";
const ACCOUNTS_HEADING_ID = "bank-accounts";

/** Each direction's toggle, by its id. */
export const DIRECTION_LABELS: Record<DirectionId, string> = {
  to_savings: "Til sparekontoen",
  to_current: "Til brukskontoen",
  to_bsu: "Til BSU",
};

/** The BSU is boligsparing: the house. */
const ACCOUNT_ICONS: Record<Account, IconName> = {
  current: "wallet",
  savings: "piggy",
  bsu: "home",
};

type BankProps = {
  view: PlayerView;
  bank: BankPart;
  /** The open month's name, the transactions' heading. */
  monthName: string;
  pendingAction: PendingAction | null;
  offline: boolean;
  chrome: string | null;
  refusal: Refusal | null;
  /** The page session: the «Forenklet» disclosures marked as seen in this page (Story 9.3). */
  session?: PageSession | null;
};

/** The first direction with money to move, else the first. */
function firstOpen(directions: Direction[]): DirectionId {
  return (directions.find((d) => d.locked_reason === null) ?? directions[0]).id;
}

/** The action a direction sends. */
function actionFor(direction: Direction, amount: number) {
  return direction.kind === "bsu_deposit"
    ? ({ type: "bsu_deposit", amount } as const)
    : ({ type: "transfer", source: direction.source, amount } as const);
}

export function Bank({
  view,
  bank,
  monthName,
  pendingAction,
  offline,
  chrome,
  refusal,
  session = null,
}: BankProps) {
  const router = useRouter();
  const disclosures = disclosuresFor(view, session, "bank");
  const [selected, setSelected] = useState<DirectionId>(() => firstOpen(bank.directions));
  const [value, setValue] = useState("");
  const [clientError, setClientError] = useState<string | null>(null);
  const [confirming, setConfirming] = useState(false);
  // The last amount action was the transfer's (not the card's): its refusal is this field's.
  const [moveSent, setMoveSent] = useState(false);
  // The withdrawal the sheet was opened for: it stays mounted after the BSU closes, so it
  // can close and hand focus on (the view's `bsu_withdraw` is null by then).
  const [opened, setOpened] = useState<BankPart["bsu_withdraw"]>(null);
  // The moped's sell sheet or a purchase's confirm sheet (#382) is open (`OpenOptions`
  // tells): its «Prøv igjen» is the only one.
  const [optionsSheetOpen, setOptionsSheetOpen] = useState(false);
  const confirmingRef = useRef(false);
  const focusAccountsOnClose = useRef(false);
  const field = useRef<HTMLInputElement>(null);
  const accountsHeading = useRef<HTMLHeadingElement>(null);
  const monthHeading = useRef<HTMLHeadingElement>(null);
  const toggles = useRef<Partial<Record<DirectionId, HTMLButtonElement | null>>>({});
  const saving = pendingAction !== null;
  const stillTrying = pendingAction?.stillTrying ?? false;
  const withdrawing = pendingAction?.action.type === "bsu_withdraw";
  // A spending level, a cost stop or an option saving: the transfer's «Flytt» doesn't read
  // «Lagrer …».
  const selling = pendingAction?.action.type === "sell_moped";
  const buying =
    pendingAction?.action.type === "take_option" || pendingAction?.action.type === "buy_moped";
  const borrowing = pendingAction?.action.type === "borrow_car";
  const otherSaving =
    pendingAction?.action.type === "set_spending_level" ||
    pendingAction?.action.type === "stop_cost" ||
    pendingAction?.action.type === "take_option" ||
    pendingAction?.action.type === "take_card" ||
    pendingAction?.action.type === "set_card_payment" ||
    pendingAction?.action.type === "pay_card" ||
    pendingAction?.action.type === "buy_moped" ||
    selling ||
    borrowing;
  const direction = bank.directions.find((d) => d.id === selected) ?? bank.directions[0];
  const locked = direction.locked_reason;
  const withdraw = bank.bsu_withdraw;
  const sheetWithdraw = withdraw ?? opened;
  // What says why the bank's controls are locked while an action saves.
  const savingId = withdrawing
    ? WITHDRAW_BUTTON_ID
    : selling
      ? SELL_BUTTON_ID
      : borrowing
        ? CAR_BUTTON_ID
        : otherSaving
          ? undefined
          : SAVING_BUTTON_ID;
  const moveSaving = saving && !withdrawing && !otherSaving;
  // The transfer's still-trying «Prøv igjen», unless the action has its own on screen: the
  // BSU sheet while it is open (#504), the sell sheet or a purchase's confirm sheet while it
  // is open (#458, #382) and the car's pill each show one, so one is on screen at a time.
  // `confirming` is the BSU sheet's open.
  const transferRetry =
    stillTrying &&
    !(withdrawing && confirming) &&
    !borrowing &&
    !((selling || buying) && optionsSheetOpen);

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
    refusal && moveSent && AMOUNT_REFUSALS.has(refusal.code)
      ? refusal.code === "amount_out_of_range"
        ? direction.range_error
        : refusal.message
      : null;
  const error = clientError ?? refused;

  function pick(next: DirectionId) {
    if (saving || next === selected) return;
    setSelected(next);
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
      toggles.current[selected]?.focus();
    }
  }

  function openConfirm(next: boolean) {
    confirmingRef.current = next;
    setConfirming(next);
  }

  /** The sheet closed (Esc, the scrim, ×, «Avbryt» or after the answer). */
  function onSheetClose() {
    openConfirm(false);
    if (focusAccountsOnClose.current) {
      focusAccountsOnClose.current = false;
      accountsHeading.current?.focus();
    }
  }

  async function withdrawAll() {
    if (saving || offline || !withdraw || withdraw.locked_reason) return;
    const outcome = await sendAction({ type: "bsu_withdraw" }, view);
    if (outcome === "logged-out") {
      router.replace(LOGGED_OUT_HREF);
      return;
    }
    if (outcome === "sent") {
      const payout = getSnapshot().envelope?.state.bank?.entries.find((e) => e.kind === "from_bsu");
      announce(payout ? `${WITHDRAWN_MESSAGE}: ${payout.amount_text}` : `${WITHDRAWN_MESSAGE}.`);
      if (confirmingRef.current) {
        focusAccountsOnClose.current = true;
        openConfirm(false);
      } else {
        accountsHeading.current?.focus();
      }
      return;
    }
    // The withdrawal is over without a payout. The message is the chrome line (or the
    // offline bar); the sheet closes to show it, and focus goes to the accounts' heading
    // (the withdrawal button may be gone: bsu_closed).
    if (outcome !== "busy" && outcome !== "offline" && outcome !== "aborted") {
      if (confirmingRef.current) {
        focusAccountsOnClose.current = true;
        openConfirm(false);
      } else {
        accountsHeading.current?.focus();
      }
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
    setMoveSent(true);
    const sent = value;
    const sentDirection = direction;
    const outcome = await sendAction(actionFor(sentDirection, parsed.amount), view);
    if (outcome === "logged-out") {
      router.replace(LOGGED_OUT_HREF);
      return;
    }
    if (outcome === "sent") {
      setValue((now) => (now === sent ? "" : now));
      const shown = getSnapshot().envelope?.state.bank;
      const newest = shown?.entries[0];
      // After the render that may have closed the field (nothing left to move).
      requestAnimationFrame(() => focusField());
      // A deposit cut to the year's cap says how much went in and how much stayed.
      if (sentDirection.kind === "bsu_deposit" && shown?.bsu_note) {
        announce(shown.bsu_note);
        return;
      }
      // The newest row is this move unless another device's came after it.
      const ours = newest?.kind === sentDirection.id && newest.amount === parsed.amount;
      announce(ours ? `${newest.text}: ${newest.amount_text}` : MOVED_MESSAGE);
      return;
    }
    if (outcome === "refused") {
      const shown = getSnapshot().refusal;
      if (shown && AMOUNT_REFUSALS.has(shown.code)) {
        const after = getSnapshot().envelope?.state.bank?.directions.find(
          (d) => d.id === sentDirection.id,
        );
        const message =
          shown.code === "amount_out_of_range" ? (after?.range_error ?? null) : shown.message;
        focusField(message ?? undefined);
        return;
      }
    }
    // The answer may have locked the direction (the BSU closed on another device), and the
    // field goes with the focus in it. After that render focus goes to the toggle, unless
    // the player has moved it. Focus on the page or on <main> counts as lost: WebKit puts it
    // on <main tabindex="-1"> after a tap on «Flytt», since it doesn't focus a button (#269).
    requestAnimationFrame(() => {
      const focus = document.activeElement;
      const lost = focus === null || focus === document.body || focus.tagName === "MAIN";
      if (!field.current && lost) {
        toggles.current[sentDirection.id]?.focus();
      }
    });
  }

  return (
    <div className={styles.bank}>
      <div className={styles.head}>
        <Link href="/hjem" className={styles.back} aria-label={BACK_LABEL}>
          <Icon name="back" />
        </Link>
        <HeadingRow>
          <h1 tabIndex={-1}>{BANK_TITLE}</h1>
          <DisclosureInfo disclosures={disclosures} />
        </HeadingRow>
      </div>
      {view.crisis?.check && <CrisisBand check={view.crisis.check} />}
      <DisclosureNote disclosures={disclosures} />

      <section className={styles.card} aria-labelledby={ACCOUNTS_HEADING_ID}>
        <h2 id={ACCOUNTS_HEADING_ID} ref={accountsHeading} tabIndex={-1} className={styles.heading}>
          {ACCOUNTS_LABEL}
        </h2>
        <ul className={`${accountListClass} ${styles.accounts}`}>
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
        {withdraw && (
          <div className={styles.withdraw}>
            {withdraw.locked_reason ? (
              <LockedButton variant="secondary" block reason={withdraw.locked_reason}>
                {WITHDRAW_LABEL}
              </LockedButton>
            ) : (
              <Button
                variant="secondary"
                block
                locked={offline || saving}
                aria-describedby={offline ? OFFLINE_BAR_ID : saving ? savingId : undefined}
                aria-haspopup="dialog"
                onClick={() => {
                  if (offline || saving) return;
                  setOpened(withdraw);
                  openConfirm(true);
                }}
              >
                {WITHDRAW_LABEL}
              </Button>
            )}
          </div>
        )}
        {sheetWithdraw && (
          <BsuWithdrawSheet
            open={confirming}
            onClose={onSheetClose}
            withdraw={sheetWithdraw}
            saving={withdrawing}
            stillTrying={withdrawing && stillTrying}
            offline={offline}
            onConfirm={() => void withdrawAll()}
            onRetry={retryNow}
          />
        )}
      </section>

      {view.credit && (
        <CardPanel
          view={view}
          credit={view.credit}
          pendingAction={pendingAction}
          offline={offline}
          onSend={() => setMoveSent(false)}
        />
      )}

      {view.credit?.family?.loan && (
        <FamilyLoanPanel
          view={view}
          loan={view.credit.family.loan}
          pendingAction={pendingAction}
          offline={offline}
          onSend={() => setMoveSent(false)}
        />
      )}

      {view.credit?.loan && (
        <LoanPanel
          view={view}
          loan={view.credit.loan}
          pendingAction={pendingAction}
          offline={offline}
          onSend={() => setMoveSent(false)}
        />
      )}

      <PaymentPlanPanel
        view={view}
        pendingAction={pendingAction}
        offline={offline}
        onSend={() => setMoveSent(false)}
      />

      {view.explain && <UpcomingCosts upcoming={view.explain.upcoming} />}
      <SavingsPanel view={view} pendingAction={pendingAction} offline={offline} />

      {bank.life_goal && <LifeGoal goal={bank.life_goal} />}

      <section className={`${styles.card} ${styles.moveCard}`} aria-labelledby="bank-move">
        <h2 id="bank-move" className={styles.heading}>
          {MOVE_HEADING}
        </h2>
        <div className={styles.segmented} role="group" aria-label={DIRECTION_LABEL}>
          {bank.directions.map((d) => (
            <button
              key={d.id}
              ref={(element) => {
                toggles.current[d.id] = element;
              }}
              type="button"
              className={styles.toggle}
              aria-pressed={d.id === selected}
              aria-disabled={saving ? "true" : undefined}
              aria-describedby={saving ? savingId : undefined}
              onClick={() => pick(d.id)}
            >
              {DIRECTION_LABELS[d.id]}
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
              saving={moveSaving}
              locked={offline || withdrawing || otherSaving}
              aria-describedby={
                offline ? OFFLINE_BAR_ID : withdrawing ? WITHDRAW_BUTTON_ID : undefined
              }
            >
              {moveSaving ? (stillTrying ? STILL_TRYING_MESSAGE : SAVING_MESSAGE) : MOVE_LABEL}
            </Button>
          </form>
        )}
        {direction.kind === "bsu_deposit" && bank.bsu_note && (
          <p className={styles.note}>{bank.bsu_note}</p>
        )}
        {(chrome || transferRetry) && (
          <ChromeLine className={styles.chromeGap} onRetry={transferRetry ? retryNow : undefined}>
            {chrome}
          </ChromeLine>
        )}
      </section>

      <SpendingLevels
        view={view}
        spending={bank.spending}
        saving={saving}
        offline={offline}
        savingId={savingId}
      />

      <EverydayCosts
        view={view}
        costs={bank.everyday_costs}
        saving={saving}
        offline={offline}
        savingId={savingId}
        onEmptied={() => monthHeading.current?.focus()}
      />

      <OpenOptions
        view={view}
        options={view.phone?.options ?? []}
        mopedOffers={view.belongings?.moped_offers ?? []}
        moped={view.belongings?.moped ?? null}
        saving={saving}
        offline={offline}
        savingId={savingId}
        selling={selling}
        stillTrying={stillTrying}
        onEmptied={() => monthHeading.current?.focus()}
        onSheetOpenChange={setOptionsSheetOpen}
      />

      {view.belongings?.car && (
        <CarPanel
          view={view}
          car={view.belongings.car}
          pendingAction={pendingAction}
          offline={offline}
          savingId={savingId}
          stillTrying={borrowing && stillTrying}
        />
      )}

      <section className={styles.card} aria-labelledby="bank-month">
        <h2 id="bank-month" ref={monthHeading} tabIndex={-1} className={styles.heading}>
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
                earlier={earlierForEntry(view, entry.id)}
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
