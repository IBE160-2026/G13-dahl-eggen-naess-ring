"use client";

// The parents' car in the bank (FR-30, FR-23, UX-DR23, UX-DR31; DESIGN «Card panel»,
// «Option row»; EXPERIENCE «Open options»; Story 8.5), on /penger after «Kan kjøpes eller
// selges» while the car licence is held. Every text and figure is the view's
// `belongings.car` (AD-13):
//
// - the name as the heading, the description, and «Bensin i måneden» with the kroner a
//   borrowed month costs;
// - the open month's state («Du låner bilen.» / «Du låner ikke bilen nå.»), and while a pick
//   changes next month the month it applies from («Du låner bilen fra mai.»);
// - one pill, «Lån bilen» or «Slutt å låne», which sends `borrow_car` with the view's
//   `action_borrow` (a second press undoes a pick). In month 60 it is locked with the
//   engine's reason as its meta line (UX-DR31), since a pick has no month left; in the
//   setup or on a finished life the reason says that instead (#550, UX-DR11).
//
// The send has the Saving state («Lagrer …», «Prøver fortsatt …» while it is still trying,
// with «Prøv igjen» on a chrome line under the pill, as the moped's sale sheet) and is
// locked offline (described by the offline bar), while another action saves, and when the
// view says `locked` (a finished life or the setup). On success the new change line (or the
// state) is announced; a refusal is the chrome line.
import { useRouter } from "next/navigation";
import type { PlayerView } from "@/shared/api/client";
import { retryNow, sendAction, type PendingAction } from "@/shared/api/game";
import { LOGGED_OUT_HREF, SAVING_MESSAGE, STILL_TRYING_MESSAGE } from "@/shared/api/messages";
import { getSnapshot } from "@/shared/api/store";
import { Button } from "@/shared/ui/Button/Button";
import { ChromeLine } from "@/shared/ui/ChromeLine/ChromeLine";
import { announce } from "@/shared/ui/LiveRegion/announce";
import { LockedButton } from "@/shared/ui/LockedButton/LockedButton";
import { OFFLINE_BAR_ID } from "@/shared/ui/OfflineBar/OfflineBar";
import styles from "./CarPanel.module.css";

export type Car = NonNullable<NonNullable<PlayerView["belongings"]>["car"]>;

/** The pill's id: while it saves, it says why the bank's other controls are locked. */
export const CAR_BUTTON_ID = "car-borrow-button";
const HEADING_ID = "bank-car";

type CarPanelProps = {
  view: PlayerView;
  car: Car;
  pendingAction: PendingAction | null;
  offline: boolean;
  /** What says why the pill is locked while another action saves. */
  savingId?: string;
  /** The car's own send is still trying (Story 2.8). */
  stillTrying?: boolean;
};

export function CarPanel({
  view,
  car,
  pendingAction,
  offline,
  savingId,
  stillTrying = false,
}: CarPanelProps) {
  const router = useRouter();
  const sending = pendingAction?.action.type === "borrow_car";
  const saving = pendingAction !== null;
  const locked = offline || car.locked || (saving && !sending);

  async function send() {
    if (saving || offline || car.locked) return;
    const outcome = await sendAction({ type: "borrow_car", borrow: car.action_borrow }, view);
    if (outcome === "logged-out") {
      router.replace(LOGGED_OUT_HREF);
      return;
    }
    if (outcome !== "sent") return;
    const shown = getSnapshot().envelope?.state.belongings?.car;
    if (shown) announce(shown.change_text ?? shown.status_text);
  }

  return (
    <section className={styles.card} aria-labelledby={HEADING_ID} data-belonging="car">
      <h2 id={HEADING_ID} className={styles.heading}>
        {car.name}
      </h2>
      <p className={styles.description}>{car.description}</p>
      <p className={styles.row}>
        <span>{car.fuel_label}</span>
        <span className={styles.value}>{car.fuel_text}</span>
      </p>
      <p className={styles.status}>{car.status_text}</p>
      {car.change_text && <p className={styles.change}>{car.change_text}</p>}
      <div className={styles.action}>
        {car.locked_reason ? (
          <LockedButton variant="secondary" reason={car.locked_reason}>
            {car.action_label}
          </LockedButton>
        ) : (
          <Button
            id={CAR_BUTTON_ID}
            variant="secondary"
            saving={sending}
            locked={locked && !sending}
            aria-describedby={offline ? OFFLINE_BAR_ID : saving && !sending ? savingId : undefined}
            onClick={() => void send()}
          >
            {sending ? (stillTrying ? STILL_TRYING_MESSAGE : SAVING_MESSAGE) : car.action_label}
          </Button>
        )}
      </div>
      {sending && stillTrying && <ChromeLine className={styles.chromeGap} onRetry={retryNow} />}
    </section>
  );
}
