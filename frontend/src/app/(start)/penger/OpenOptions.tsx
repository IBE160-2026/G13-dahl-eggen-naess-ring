"use client";

// «Kan kjøpes eller selges» (FR-48, FR-18, FR-29; EXPERIENCE «Open options»; Stories 5.4 and
// 8.3): the player's open options from the view's `phone.options`, each the same
// `OptionCard` its offer's thread shows, so the name, price, status and button agree. A
// locked one shows its age («fra 18 år»), one the player can't pay yet «Mangler … kr», a
// blocked one the engine's reason; taken and expired ones aren't listed. «Kjøp» sends
// `take_option`; on success the option leaves the list and focus goes to the section's
// heading (or, with no option left, the place the caller names).
//
// Story 8.3: the moped's two rows (used, then new) from the view's `belongings` part, in
// the same `OptionCard`, which sends `buy_moped{model}` (one tap, no sheet: the price is on
// the row). With a moped owned the rows are gone and the moped's own row shows its value
// now and «Selg» (`OwnedMopedRow`), which asks once in a sheet (`MopedSellSheet`). On a sale
// the sheet closes, focus goes to the section's heading and «Mopeden er solgt.» is
// announced; any other answer (a refusal, a save the server gave up, a game changed on
// another device) closes the sheet too, since its message is the chrome line. The sheet
// stays mounted after the sale with the moped it was opened for, so it can close and hand
// focus on. A sale that ends after the sheet was closed (offline it may be, while the sale
// waits) moves focus only if it is still in the section, or was lost with the row the sale
// removed: the player who has moved on keeps their place (PR #400 review). Hidden with no
// option, no moped row and no moped.
//
// #382: every row that costs money (the open options and the moped's two rows) asks once in
// its confirm sheet (`OptionCard`) before it sends. On a purchase focus goes to the section's
// heading as before; `OptionCard` skips that when the player closed the sheet offline and
// moved on.
import { useRouter } from "next/navigation";
import { useRef, useState } from "react";
import { MopedSellSheet, OwnedMopedRow, type OwnedMoped } from "@/features/belongings/OwnedMoped";
import type { OpenOption } from "@/features/phone/OptionCard";
import { OptionCard } from "@/features/phone/OptionCard";
import type { PlayerView } from "@/shared/api/client";
import { retryNow, sendAction } from "@/shared/api/game";
import { LOGGED_OUT_HREF, MOPED_SOLD_MESSAGE, OPEN_OPTIONS_HEADING } from "@/shared/api/messages";
import { announce } from "@/shared/ui/LiveRegion/announce";
import styles from "./Bank.module.css";

type MopedOffer = NonNullable<PlayerView["belongings"]>["moped_offers"][number];

type OpenOptionsProps = {
  view: PlayerView;
  options: OpenOption[];
  /** The moped's buy rows (Story 8.3); empty while one is owned. */
  mopedOffers?: MopedOffer[];
  /** The moped owned, or null. */
  moped?: OwnedMoped | null;
  saving: boolean;
  offline: boolean;
  savingId?: string;
  /** A sale is out, and it has gone past its first try. */
  selling?: boolean;
  stillTrying?: boolean;
  /** Where focus goes when the last option leaves the list. */
  onEmptied?: () => void;
  /** The sell sheet or a purchase's confirm sheet opened or closed: while one is open its
   *  «Prøv igjen» is the only one. */
  onSheetOpenChange?: (open: boolean) => void;
};

export function OpenOptions({
  view,
  options,
  mopedOffers = [],
  moped = null,
  saving,
  offline,
  savingId,
  selling = false,
  stillTrying = false,
  onEmptied,
  onSheetOpenChange,
}: OpenOptionsProps) {
  const router = useRouter();
  const heading = useRef<HTMLHeadingElement>(null);
  const card = useRef<HTMLElement>(null);
  const [confirming, setConfirming] = useState(false);
  // The moped the sheet was opened for: it stays mounted after the sale (the view's moped
  // is null by then), so it can close and hand focus on.
  const [opened, setOpened] = useState<OwnedMoped | null>(null);
  const confirmingRef = useRef(false);
  const focusHeadingOnClose = useRef(false);
  const sheetMoped = moped ?? opened;

  function focusHeading() {
    if (heading.current?.isConnected) heading.current.focus();
    else onEmptied?.();
  }

  /** Whether focus is still the section's, or lost (on the body) with a row that left. */
  function focusStillHere() {
    const active = document.activeElement;
    if (active === null || active === document.body) return true;
    return card.current?.contains(active) ?? false;
  }

  function openConfirm(next: boolean) {
    confirmingRef.current = next;
    setConfirming(next);
    onSheetOpenChange?.(next);
  }

  /** The sheet closed (Esc, the scrim, ×, «Avbryt» or after the answer). */
  function onSheetClose() {
    openConfirm(false);
    if (focusHeadingOnClose.current) {
      focusHeadingOnClose.current = false;
      requestAnimationFrame(focusHeading);
    }
  }

  /** After the answer: the sheet closes and focus goes to the heading. With the sheet
   *  already closed, focus moves only if the player hasn't moved on. */
  function settle() {
    if (confirmingRef.current) {
      focusHeadingOnClose.current = true;
      openConfirm(false);
    } else {
      requestAnimationFrame(() => {
        if (focusStillHere()) focusHeading();
      });
    }
  }

  async function sell() {
    // The moped is gone from the view (sold on another device): close the stale sheet.
    if (!moped) {
      settle();
      return;
    }
    if (saving || offline || moped.locked) return;
    const outcome = await sendAction({ type: "sell_moped" }, view);
    if (outcome === "logged-out") {
      router.replace(LOGGED_OUT_HREF);
      return;
    }
    if (outcome === "sent") {
      announce(MOPED_SOLD_MESSAGE);
      settle();
      return;
    }
    // The sale is over without a payout: its message is the chrome line (or the offline
    // bar), and the sheet closes to show it.
    if (outcome !== "busy" && outcome !== "offline" && outcome !== "aborted") settle();
  }

  const shown = options.length > 0 || mopedOffers.length > 0 || moped !== null;
  if (!shown && !sheetMoped) return null;
  return (
    <>
      {shown && (
        <section ref={card} className={styles.card} aria-labelledby="bank-options">
          <h2 id="bank-options" ref={heading} tabIndex={-1} className={styles.heading}>
            {OPEN_OPTIONS_HEADING}
          </h2>
          <ul className={styles.options}>
            {options.map((option) => (
              <OptionCard
                key={option.option}
                view={view}
                option={option}
                variant="row"
                saving={saving}
                offline={offline}
                savingId={savingId}
                stillTrying={stillTrying}
                onSheetOpenChange={onSheetOpenChange}
                onTaken={focusHeading}
              />
            ))}
            {mopedOffers.map((offer) => (
              <OptionCard
                key={`moped-${offer.model}`}
                view={view}
                option={offer}
                variant="row"
                saving={saving}
                offline={offline}
                savingId={savingId}
                action={{ type: "buy_moped", model: offer.model }}
                stillTrying={stillTrying}
                onSheetOpenChange={onSheetOpenChange}
                onTaken={focusHeading}
              />
            ))}
            {moped && (
              <OwnedMopedRow
                moped={moped}
                saving={saving}
                offline={offline}
                savingId={savingId}
                onSell={() => {
                  setOpened(moped);
                  openConfirm(true);
                }}
              />
            )}
          </ul>
        </section>
      )}
      {sheetMoped && (
        <MopedSellSheet
          open={confirming}
          onClose={onSheetClose}
          moped={sheetMoped}
          saving={selling}
          stillTrying={selling && stillTrying}
          offline={offline}
          onConfirm={() => void sell()}
          onRetry={retryNow}
        />
      )}
    </>
  );
}
