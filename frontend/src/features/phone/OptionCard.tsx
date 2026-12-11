"use client";

// An open option (FR-48, FR-45, FR-18; EXPERIENCE «Open options»; DESIGN «Option row»;
// Story 5.4). The same view (`OptionView`) shows in the bank's «Kan kjøpes eller selges»
// (`variant="row"`) and in its offer's thread (`variant="card"`, with the tip), so the name,
// the price, the status and the button are the same everywhere. Every text and figure is
// the engine's; only the announcement is chrome.
//
// By status: `available` has the engine's button («Kjøp»), locked like the bank's other
// controls (offline, while an action saves) and when the view says `locked` (a finished
// life or the setup); `locked` (before its month, «fra 18 år»), `missing_money` («Mangler
// 12 000 kr») and `blocked` (the condition's line) have the button locked with the status
// as its reason, so it can't be tapped (UX-DR31); `taken` and `expired` have no button,
// only the status line. A tap sends `take_option{option}`, or the `action` the caller gives
// (Story 8.3: the bank's moped rows send `buy_moped{model}`); on success «<name> er kjøpt.»
// is announced and `onTaken` runs after the render. A refusal is the chrome line.
import { useRouter } from "next/navigation";
import type { GameAction, PlayerView } from "@/shared/api/client";
import { sendAction } from "@/shared/api/game";
import { LOGGED_OUT_HREF, optionTakenMessage } from "@/shared/api/messages";
import { Button } from "@/shared/ui/Button/Button";
import { announce } from "@/shared/ui/LiveRegion/announce";
import type { components } from "@/shared/api/schema";
import { LockedButton } from "@/shared/ui/LockedButton/LockedButton";
import { OFFLINE_BAR_ID } from "@/shared/ui/OfflineBar/OfflineBar";
import styles from "./OptionCard.module.css";

export type OpenOption = components["schemas"]["OptionView"];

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
}: OptionCardProps) {
  const router = useRouter();

  async function take() {
    if (saving || offline || option.locked) return;
    const outcome = await sendAction(sent ?? { type: "take_option", option: option.option }, view);
    if (outcome === "logged-out") {
      router.replace(LOGGED_OUT_HREF);
      return;
    }
    if (outcome !== "sent") return;
    announce(optionTakenMessage(option.name));
    requestAnimationFrame(() => onTaken?.());
  }

  const label = (
    <>
      {option.action_label} <span className={styles.hidden}>{option.name}</span>
    </>
  );
  let action = null;
  if (option.status === "available") {
    const locked = offline || saving || option.locked;
    action = (
      <Button
        variant={variant === "card" ? "primary" : "secondary"}
        locked={locked}
        aria-describedby={offline ? OFFLINE_BAR_ID : saving ? savingId : undefined}
        onClick={() => void take()}
      >
        {label}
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
    </>
  );
  return variant === "row" ? (
    <li className={styles.row} data-option={option.option}>
      {body}
    </li>
  ) : (
    <div className={styles.card} data-option={option.option}>
      {body}
    </div>
  );
}
