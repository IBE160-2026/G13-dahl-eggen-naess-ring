"use client";

// An open option (FR-48, FR-45, FR-18; EXPERIENCE «Open options»; DESIGN «Option row»;
// Story 5.4). The same view (`OptionView`) shows in the bank's «Kan kjøpes eller selges»
// (`variant="row"`) and in its offer's thread (`variant="card"`, with the tip), so the name,
// the price, the status and the button are the same everywhere. Every text and figure is
// the engine's; only the announcement is chrome.
//
// By status: `available` has the engine's button («Kjøp»), locked like the bank's other
// controls (offline, while an action saves, described by the offline bar or `savingId`);
// in the setup or on a finished life the view's `locked_reason` («Du kan kjøpe når
// oppstarten er ferdig.», «Spillet er avsluttet, så du kan ikke kjøpe noe.») is read with the
// locked button (#549, UX-DR11), and it opens no sheet. `locked` (before its month, «fra 18
// år»), `missing_money` («Mangler 12 000 kr») and `blocked` (the condition's line) have the
// button locked with the status as its reason, so it can't be tapped (UX-DR31); `taken` and
// `expired` have no button, only the status line. A tap sends `take_option{option}`, or the
// `action` the caller gives (Story 8.3: the bank's moped rows send `buy_moped{model}`); on
// success «<name> er kjøpt.» is announced and `onTaken` runs after the render. A refusal is
// the chrome line.
//
// #382: an available option that costs money carries the engine's `confirm` part, and its
// button opens a confirm sheet (DESIGN «Sheet»; EXPERIENCE «Open options») in place of
// sending: the heading, the price line, which account pays and that it can't be undone,
// then «Avbryt» first and the purchase (the row's own label) second, safe first as in the
// moped's sell sheet. Only the sheet's button sends. While it saves the sheet can't be
// closed and the button reads «Lagrer …» (then «Prøver fortsatt …» with «Prøv igjen» under
// it); offline the button is locked, described by the offline bar, and ×, Esc and the scrim
// close it again, since the purchase keeps trying behind it. On a purchase the sheet closes
// and `onTaken` runs (unless the player closed the sheet while it saved and moved on); any other answer (a refusal, a save the server gave up, a game changed
// on another device) closes it too, since its message is the chrome line. An option with no
// `confirm` (no price) still sends on the tap, and its own button then reads «Lagrer …»
// (then «Prøver fortsatt …») until the answer, as the thread's other answers do (#549), so
// the thread needs no `savingId`. The
// option's name follows the label for a screen reader only when the label doesn't say it
// already («Kjøp brukt moped»).
import { useRouter } from "next/navigation";
import { useEffect, useEffectEvent, useId, useRef, useState } from "react";
import type { GameAction, PlayerView } from "@/shared/api/client";
import { retryNow, sendAction } from "@/shared/api/game";
import {
  LOGGED_OUT_HREF,
  optionTakenMessage,
  SAVING_MESSAGE,
  STILL_TRYING_MESSAGE,
} from "@/shared/api/messages";
import { Button } from "@/shared/ui/Button/Button";
import { ChromeLine } from "@/shared/ui/ChromeLine/ChromeLine";
import { announce } from "@/shared/ui/LiveRegion/announce";
import type { components } from "@/shared/api/schema";
import { LockedButton } from "@/shared/ui/LockedButton/LockedButton";
import { OFFLINE_BAR_ID } from "@/shared/ui/OfflineBar/OfflineBar";
import { Sheet } from "@/shared/ui/Sheet/Sheet";
import styles from "./OptionCard.module.css";

export type OpenOption = components["schemas"]["OptionView"];
type PurchaseConfirm = NonNullable<OpenOption["confirm"]>;

/** The confirm sheet's safe button (chrome). */
export const CANCEL_LABEL = "Avbryt";

/** The statuses that keep a button, locked with the status as its reason. */
const LOCKED_BY_STATUS = new Set(["locked", "missing_money", "blocked"]);

type OptionCardProps = {
  view: PlayerView;
  option: OpenOption;
  /** `row` in the bank's list (a list item), `card` in the offer's thread (with the tip). */
  variant: "row" | "card";
  saving: boolean;
  offline: boolean;
  /** What says why the button is locked while an action saves. */
  savingId?: string;
  /** Runs after the render that follows a successful take. */
  onTaken?: () => void;
  /** What a tap sends; `take_option{option}` when not given. */
  action?: GameAction;
  /** The pending action has gone past its first try (its sheet shows «Prøv igjen»). */
  stillTrying?: boolean;
  /** The confirm sheet opened or closed: while it is open its «Prøv igjen» is the only one. */
  onSheetOpenChange?: (open: boolean) => void;
};

export function OptionCard({
  view,
  option,
  variant,
  saving,
  offline,
  savingId,
  onTaken,
  action: sent,
  stillTrying = false,
  onSheetOpenChange,
}: OptionCardProps) {
  const router = useRouter();
  const [confirming, setConfirming] = useState(false);
  // This card's purchase is out (sent from its sheet).
  const [buying, setBuying] = useState(false);
  // This card's take is out (sent on the tap, with no sheet: #549).
  const [taking, setTaking] = useState(false);
  // The player closed the sheet while its purchase was out (offline): they may have moved on.
  const closedWhileBuying = useRef(false);
  const root = useRef<HTMLLIElement & HTMLDivElement>(null);
  const id = useId();
  const confirmId = `${id}-buy`;
  const bodyId = `${id}-body`;
  const confirm: PurchaseConfirm | null =
    option.status === "available" ? (option.confirm ?? null) : null;
  // The sheet's texts stay after the option stops asking (bought, or taken on another
  // device), so the sheet can close itself and hand focus back.
  const [shown, setShown] = useState(confirm);
  if (confirm !== null && confirm !== shown) setShown(confirm);
  // An option that stops asking closes its sheet for good: it doesn't open again by itself
  // when the option asks again later.
  if (confirming && confirm === null) setConfirming(false);
  // The sheet is on screen: opened, and its option still asks.
  const sheetOpen = confirming && confirm !== null;
  const reportSheet = useEffectEvent((open: boolean) => onSheetOpenChange?.(open));

  // The caller hears when the sheet comes and goes, also when the row leaves with it open.
  useEffect(() => {
    if (!sheetOpen) return;
    reportSheet(true);
    return () => reportSheet(false);
  }, [sheetOpen]);

  async function take(fromSheet: boolean) {
    if (saving || offline || option.locked) return;
    if (fromSheet) {
      setBuying(true);
      closedWhileBuying.current = false;
    } else {
      setTaking(true);
    }
    const outcome = await sendAction(sent ?? { type: "take_option", option: option.option }, view);
    if (fromSheet) setBuying(false);
    else setTaking(false);
    if (outcome === "logged-out") {
      router.replace(LOGGED_OUT_HREF);
      return;
    }
    // Another action is out, or nothing could be sent now (the offline bar says so): the
    // sheet stays as it is.
    if (outcome === "busy" || outcome === "offline" || outcome === "aborted") return;
    // Any other answer closes the sheet: the purchase, or a message that is the chrome line
    // (a refusal, a save the server gave up, a game changed on another device).
    if (fromSheet) setConfirming(false);
    if (outcome !== "sent") return;
    announce(optionTakenMessage(option.name));
    const away = closedWhileBuying.current;
    closedWhileBuying.current = false;
    requestAnimationFrame(() => {
      // A player who closed the sheet and moved on keeps their place: focus moves only if it
      // is still in the card, or was lost with a row the purchase removed.
      const active = document.activeElement;
      const here = active === null || active === document.body || root.current?.contains(active);
      if (!away || here) onTaken?.();
    });
  }

  const nameSaid = option.action_label.toLowerCase().includes(option.name.toLowerCase());
  const label = (
    <>
      {option.action_label}
      {!nameSaid && (
        <>
          {" "}
          <span className={styles.hidden}>{option.name}</span>
        </>
      )}
    </>
  );
  let action = null;
  if (option.status === "available" && option.locked_reason) {
    // The setup or a finished life (#549): the engine's reason is read with the button.
    action = (
      <LockedButton
        variant={variant === "card" ? "primary" : "secondary"}
        reason={option.locked_reason}
      >
        {label}
      </LockedButton>
    );
  } else if (option.status === "available") {
    const locked = !taking && (offline || saving || option.locked);
    action = (
      <Button
        variant={variant === "card" ? "primary" : "secondary"}
        saving={taking}
        locked={locked}
        aria-haspopup={confirm ? "dialog" : undefined}
        aria-describedby={offline ? OFFLINE_BAR_ID : saving && !taking ? savingId : undefined}
        onClick={() => {
          if (locked || taking) return;
          if (confirm) setConfirming(true);
          else void take(false);
        }}
      >
        {taking ? (stillTrying ? STILL_TRYING_MESSAGE : SAVING_MESSAGE) : label}
      </Button>
    );
  } else if (LOCKED_BY_STATUS.has(option.status) && option.status_text) {
    action = (
      <LockedButton
        variant={variant === "card" ? "primary" : "secondary"}
        reason={option.status_text}
      >
        {label}
      </LockedButton>
    );
  }
  const statusLine = !action && option.status_text && (
    <p className={styles.status} data-status={option.status}>
      {option.status_text}
    </p>
  );
  const sheet = shown && (
    <Sheet
      open={sheetOpen}
      onClose={() => {
        // Only offline can the player close it while it saves (`lockedBy` is unset). A close
        // the card made itself (`sheetOpen` already false: the purchase went through and the
        // option stopped asking) isn't the player moving on, so focus still goes on.
        if (sheetOpen && buying && offline) closedWhileBuying.current = true;
        setConfirming(false);
      }}
      title={shown.heading}
      describedBy={bodyId}
      lockedBy={buying && !offline ? confirmId : undefined}
    >
      <div id={bodyId}>
        {shown.lines.map((line, index) => (
          <p key={index} className={index === 0 ? styles.sheetPrice : styles.sheetLine}>
            {line}
          </p>
        ))}
      </div>
      <div className={styles.sheetButtons}>
        <Button
          variant="secondary"
          block
          locked={buying}
          aria-describedby={buying ? confirmId : undefined}
          onClick={() => {
            if (!buying) setConfirming(false);
          }}
        >
          {CANCEL_LABEL}
        </Button>
        <Button
          id={confirmId}
          variant="primary"
          block
          saving={buying}
          locked={!buying && (offline || saving || option.locked)}
          aria-describedby={offline ? OFFLINE_BAR_ID : undefined}
          onClick={() => {
            if (!buying) void take(true);
          }}
        >
          {buying ? (stillTrying ? STILL_TRYING_MESSAGE : SAVING_MESSAGE) : shown.confirm_label}
        </Button>
      </div>
      {buying && stillTrying && <ChromeLine className={styles.chromeGap} onRetry={retryNow} />}
    </Sheet>
  );
  const body = (
    <>
      <div className={styles.line}>
        <span className={styles.name}>{option.name}</span>
        {option.price_text && <span className={styles.price}>{option.price_text}</span>}
      </div>
      <p className={styles.description}>{option.description}</p>
      {variant === "card" && option.tip && <p className={styles.tip}>{option.tip}</p>}
      {statusLine}
      {action && <div className={styles.action}>{action}</div>}
      {sheet}
    </>
  );
  return variant === "row" ? (
    <li ref={root} className={styles.row} data-option={option.option}>
      {body}
    </li>
  ) : (
    <div ref={root} className={styles.card} data-option={option.option}>
      {body}
    </div>
  );
}
