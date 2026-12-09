"use client";

// Surface 08, «Hjem» (FR-14, FR-49, UX-DR6, UX-DR9, UX-DR38; mockup V.hjem; Story 2.6).
// A visually hidden h1 («Hjem, januar»), the timeline, the mirror-selfie scene with the
// nickname marker, «Denne måneden» with the engine's sentence, and one CTA. Every text
// comes from the view: the CTA reads «Fortsett til <next month>», or «Se hvordan det gikk»
// in month 60. A tap sends one continue with the view's `plan_version`; while it saves the
// CTA reads «Lagrer …» and keeps focus, then «Prøver fortsatt …» with «Prøv igjen» in the
// chrome line once the game client is still trying (Story 2.8). It reads the pending
// action from the store, so a remount during a save shows the same. Offline, the CTA is
// locked and described by the offline bar. Continue answers with no result: a quiet month
// opens on this hub again (the gate key holds the month, so focus and the announcement
// move), an active month on its event. A completed life has no CTA: the engine's text
// stands in for it until the ending exists (Story 4.4), and «Meny» still works. The CTA
// shows only while nothing is pending: the engine refuses continue then (cannot_continue),
// so a hub reached with a step still open offers no button that always fails. Under
// «Denne måneden» the wellbeing tile shows the view's figures (Story 2.7), full width
// until the bank tile sits beside it (deferred, Story 3.1). Under the sentence come the
// month's chips from the engine (Story 3.1): the interest chip is a button that opens the
// interest sheet. The sheet keeps only the chip's kind and reads its lines from the hub on
// screen, so a newer view (another month, another device) shows its own calculation, and
// the sheet closes when that chip is gone. Wage and spending chips come with Epic 6, and
// the sentence stays above the chips until then. The scene has no stickers until an area
// is built. Below 768px the CTA is fixed above the tab bar; the page keeps 150px clear
// under the focused control (EXPERIENCE «Focus not obscured»).
// After «Ferdig for nå» on the year end (Story 4.1) a line says everything is saved; the
// gate change reads it after the heading, so it has no live region of its own. The
// timeline's «Året ›» and its month bar lead to /aaret (Story 4.2).
import { useRouter } from "next/navigation";
import { useState } from "react";
import { WellbeingTile } from "@/features/life/WellbeingTile";
import type { PlayerView } from "@/shared/api/client";
import { retryNow, sendAction, type PendingAction } from "@/shared/api/game";
import { LOGGED_OUT_HREF, SAVING_MESSAGE, STILL_TRYING_MESSAGE } from "@/shared/api/messages";
import { Button } from "@/shared/ui/Button/Button";
import { ChromeLine } from "@/shared/ui/ChromeLine/ChromeLine";
import { GateTop } from "@/shared/ui/GateTop/GateTop";
import { Icon } from "@/shared/ui/Icon/Icon";
import { MoneyChip, type MoneyKey } from "@/shared/ui/MoneyChip/MoneyChip";
import { OFFLINE_BAR_ID } from "@/shared/ui/OfflineBar/OfflineBar";
import { Scene } from "@/shared/ui/Scene/Scene";
import { Timeline, YEAR_HREF } from "@/shared/ui/Timeline/Timeline";
import styles from "./Hub.module.css";
import { InterestSheet } from "./InterestSheet";

/** The month summary's heading (EXPERIENCE word table). */
export const MONTH_HEADING = "Denne måneden";

type HubPart = NonNullable<PlayerView["hub"]>;
type ChipKind = HubPart["chips"][number]["kind"];

/** A hub chip's kind picks only its colour key: interest has the round one. */
const CHIP_KEYS: Record<ChipKind, MoneyKey> = { interest: "rate" };

type HubProps = {
  view: PlayerView;
  hub: HubPart;
  pendingAction: PendingAction | null;
  offline: boolean;
  chrome: string | null;
  /** The saved line after «Ferdig for nå» on the year end, or null. */
  saved?: string | null;
};

export function Hub({ view, hub, pendingAction, offline, chrome, saved = null }: HubProps) {
  const router = useRouter();
  const saving = pendingAction !== null;
  const stillTrying = pendingAction?.stillTrying ?? false;
  // The open sheet's chip kind; its lines come from the chip in the current view. When the
  // chip is gone the sheet closes (open=false), and its onClose clears the kind.
  const [sheetKind, setSheetKind] = useState<ChipKind | null>(null);
  const sheet = hub.chips.find((chip) => chip.kind === sheetKind)?.sheet ?? null;

  async function continueMonth() {
    if (saving || offline) return;
    const outcome = await sendAction({ type: "continue", plan_version: view.plan_version }, view);
    if (outcome === "logged-out") router.replace(LOGGED_OUT_HREF);
  }

  return (
    <div className={styles.hub}>
      <GateTop />
      <h1 tabIndex={-1} className={styles.hidden}>
        {hub.heading}
      </h1>
      {view.calendar && <Timeline calendar={view.calendar} yearHref={YEAR_HREF} />}
      <Scene
        art="selfie"
        alt={hub.scene.alt}
        marker={hub.scene.marker}
        look={view.life?.look}
        room={view.room}
      />
      <section className={styles.month} aria-labelledby="hub-month">
        <h2 id="hub-month">{MONTH_HEADING}</h2>
        <p>{hub.summary}</p>
        {hub.chips.length > 0 && (
          <div className={styles.chips}>
            {hub.chips.map((chip) => {
              return (
                <MoneyChip
                  key={chip.kind}
                  moneyKey={CHIP_KEYS[chip.kind]}
                  text={chip.text}
                  onInfo={chip.sheet ? () => setSheetKind(chip.kind) : undefined}
                />
              );
            })}
          </div>
        )}
      </section>
      <InterestSheet sheet={sheet} onClose={() => setSheetKind(null)} />
      {view.wellbeing && <WellbeingTile wellbeing={view.wellbeing} />}
      {saved && <p className={styles.saved}>{saved}</p>}
      {(chrome || stillTrying) && (
        <ChromeLine className={styles.chromeGap} onRetry={stillTrying ? retryNow : undefined}>
          {chrome}
        </ChromeLine>
      )}
      {hub.continue_label && view.pending === "none" ? (
        <div className={styles.cta}>
          <Button
            variant="cta"
            block
            saving={saving}
            locked={offline}
            aria-describedby={offline ? OFFLINE_BAR_ID : undefined}
            onClick={() => void continueMonth()}
          >
            {saving ? (
              stillTrying ? (
                STILL_TRYING_MESSAGE
              ) : (
                SAVING_MESSAGE
              )
            ) : (
              <>
                {hub.continue_label}
                <Icon name="arrow" />
              </>
            )}
          </Button>
        </div>
      ) : (
        hub.completed && <p className={styles.completed}>{hub.completed}</p>
      )}
    </div>
  );
}
