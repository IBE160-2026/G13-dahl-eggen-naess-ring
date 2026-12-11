"use client";

// Surface 26, «Meny» (FR-1, FR-4, FR-5, FR-44, UX-DR33; mockup V.meny). Story 1.4 builds the
// information row and the two logouts, Story 1.6 the nickname row and its sheet, Story 1.7 the
// «Slett bruker» row and its sheet, Story 1.10 the «Endre passord» row and its sheet, Story
// 4.6 the «Start et nytt liv» row and its sheet (below). /meny is a game route: it checks the
// session once on load, and a 401 ends on the login page. The same GET /api/game gives the
// nickname row its value; until it answers, the row is locked. After a nickname change it is
// fetched once more. The logouts, the deletion and the password change share one flight: while
// one is pending, every row is locked, and none is ever retried by itself (AD-18). A lost
// logout or deletion is never taken as done: one GET /api/game decides, and only a 401 counts
// as logged out. While a request is in flight, one status line under the rows says why the
// rows are locked, and every locked row points at it with aria-describedby (#210;
// LockedButton's visible reason). If the first GET fails, the same line says why the
// «Kallenavn» row stays locked.
//
// Story 4.6 (FR-43, UX-DR33): «Start et nytt liv» shows once the game store holds a life that
// is active past setup, completed or ended (the page's GET feeds the store); it is hidden with
// no life and during the setup steps, where ending early is refused. On an active life it
// opens a confirm sheet (mockup `nytt`): «Start på nytt» sends `end_early` through the game
// client, the sheet can't close while it saves and the button reads «Lagrer …», and once it is
// sent the player goes to /hjem, where the ended life shows the start screens. The sheet is
// open only while the held life is active past setup, so it closes once the life has ended
// (or another device changed it) and never sends twice; closing it then also forgets the
// open, so it can't open itself when a life is active past setup again. A refusal, a lost
// request or a dropped one (the game moved on) keeps it open with the client's chrome line;
// when the life changed under it, the sheet closes and the menu's status line carries that
// line instead (review after merge, 2026-12-10). Any other outcome closes it. On a completed
// or ended life the row only sets the page session's `playAgain` and goes to /hjem: only the
// life-goal screen sends the start (AD-17). The row is locked while a game action or the
// menu's own flight is out, and offline on an active life (a finished life's row sends
// nothing); the status line says why.
//
// Story 9.3 (FR-40, UX-DR39): «Om tallene» links to /om-tallene, before «Dette lagrer vi» as in
// the mockup, locked like it while the menu's flight is out.
import Link from "next/link";
import { useRouter } from "next/navigation";
import { useEffect, useId, useRef, useState } from "react";
import {
  getGame,
  logOut,
  logOutEverywhere,
  type ApiResult,
  type ErrorEnvelope,
  type GameApiResult,
  type GameErrorEnvelope,
} from "@/shared/api/client";
import { retryNow, sendAction, useGame } from "@/shared/api/game";
import {
  ABOUT_NUMBERS_HREF,
  ABOUT_NUMBERS_TITLE,
  OFFLINE_MESSAGE,
  SAVING_MESSAGE,
  STILL_TRYING_MESSAGE,
} from "@/shared/api/messages";
import { reset } from "@/shared/api/reset";
import { playAgain } from "@/shared/api/store";
import { Button } from "@/shared/ui/Button/Button";
import { ChromeLine } from "@/shared/ui/ChromeLine/ChromeLine";
import { Icon } from "@/shared/ui/Icon/Icon";
import { announce } from "@/shared/ui/LiveRegion/announce";
import { Sheet } from "@/shared/ui/Sheet/Sheet";
import {
  LOADING_NICKNAME,
  LOGGED_OUT_HREF,
  NICKNAME_FAILED,
  PASSWORD_CHANGED,
  TRANSPORT_MESSAGE,
  WAITING_FOR_ANSWER,
} from "./messages";
import { ChangePasswordSheet } from "./ChangePasswordSheet";
import { DeleteAccountSheet } from "./DeleteAccountSheet";
import { NicknameSheet } from "./NicknameSheet";
import styles from "./MenuActions.module.css";

type Logout = "here" | "everywhere";

export const NEW_LIFE_LABEL = "Start et nytt liv";
export const NEW_LIFE_TITLE = "Starte et nytt liv?";
export const NEW_LIFE_TEXT = "Livet du har nå, slettes og kan ikke hentes tilbake.";
export const NEW_LIFE_CONFIRM = "Start på nytt";
/** The confirm button's id: while it saves, it says why the sheet can't close. */
const NEW_LIFE_CONFIRM_ID = "menu-new-life-confirm";
const SETUP_STEPS: ReadonlySet<string> = new Set(["setup_avatar", "setup_gift"]);

const NICKNAME_CHANGED = "Kallenavnet er endret.";

/** Where each logout lands: plain «Logg ut» on the first screen, everywhere on Log in. */
const LANDING: Record<Logout, string> = { here: "/", everywhere: LOGGED_OUT_HREF };

const SEND: Record<Logout, () => Promise<ApiResult<undefined>>> = {
  here: logOut,
  everywhere: logOutEverywhere,
};

function isNotLoggedIn(result: ApiResult<unknown, ErrorEnvelope | GameErrorEnvelope>): boolean {
  return result.kind === "refused" && result.status === 401;
}

export function MenuActions() {
  const router = useRouter();
  const [confirmOpen, setConfirmOpen] = useState(false);
  // The menu's one flight: a logout, the deletion or the password change (AD-18).
  const [pending, setPending] = useState(false);
  const pendingRef = useRef(false);
  const [deleteOpen, setDeleteOpen] = useState(false);
  const [passwordOpen, setPasswordOpen] = useState(false);
  const [failed, setFailed] = useState<{ logout: Logout; message: string } | null>(null);
  const [nickname, setNickname] = useState<string | null>(null);
  const [nicknameOpen, setNicknameOpen] = useState(false);
  // The page's first GET /api/game: out, answered, or failed (no nickname, row stays locked).
  const [firstGame, setFirstGame] = useState<"loading" | "done" | "failed">("loading");
  const started = useRef(false);
  const statusId = useId();
  const everywhereId = useId();
  const newLifeId = useId();
  const [newLifeOpen, setNewLifeOpen] = useState(false);
  // The life whose end-early didn't go through (its playthrough id): the client's chrome line
  // shows in the sheet, and in the status line once the life closes the sheet, for that life only.
  const [newLifeFailed, setNewLifeFailed] = useState<string | null>(null);
  // The end-early was dropped: the sheet stays open only while the client has a line to show.
  const [newLifeDropped, setNewLifeDropped] = useState(false);
  const game = useGame();
  const view = game.envelope?.state ?? null;
  // The row: an active life past setup (end early), or a finished one (play again).
  const lifeOver = view?.status === "completed" || view?.status === "ended";
  const newLifeShown =
    view !== null && (lifeOver || (view.status === "active" && !SETUP_STEPS.has(view.pending)));
  // The sheet's life: active past setup. Once it isn't, an open sheet closes for good.
  const newLifeActive = newLifeShown && !lifeOver;
  if (newLifeOpen && !newLifeActive) setNewLifeOpen(false);
  // A dropped end-early with no chrome line (the recap was raised, or the check couldn't reach
  // the server) has nothing to say in the sheet: it closes, as before (review of #380).
  if (newLifeOpen && newLifeDropped && !game.chrome) {
    setNewLifeOpen(false);
    setNewLifeDropped(false);
  }
  const endingEarly = game.pendingAction?.action.type === "end_early";
  // Offline only locks the row on an active life: on a finished one it sends nothing.
  const newLifeOffline = game.offline && !lifeOver;
  const newLifeLocked = pending || newLifeOffline || game.pendingAction !== null;

  useEffect(() => {
    // The game route's session check, once per page (also under development double effects).
    if (started.current) return;
    started.current = true;
    void getGame().then((result) => {
      // A transport failure, an abort or a refusal other than 401 leaves the row locked.
      setFirstGame(result.kind === "ok" || isNotLoggedIn(result) ? "done" : "failed");
      if (result.kind === "ok") setNickname(result.data.state.nickname);
      if (isNotLoggedIn(result)) {
        reset();
        router.replace(LOGGED_OUT_HREF);
      }
    });
  }, [router]);

  function loggedOut() {
    reset();
    router.replace(LOGGED_OUT_HREF);
  }

  /** A later GET /api/game: its nickname updates the row, and a 401 ends the page. */
  function applyGame(result: GameApiResult) {
    if (result.kind === "ok") setNickname(result.data.state.nickname);
    if (isNotLoggedIn(result)) loggedOut();
  }

  function nicknameSaved(saved: string, game: GameApiResult | null) {
    setNicknameOpen(false);
    // The stored form of what was typed, so the row matches the announcement even if the
    // refetch fails; the refetch's nickname then wins.
    setNickname(saved);
    announce(NICKNAME_CHANGED);
    // AD-18: the game is fetched after a nickname change, unless the check after a lost
    // answer already did.
    if (game) applyGame(game);
    else void getGame().then(applyGame);
  }

  /** Claims the flight; false while a logout, the deletion or a password change is pending. */
  function claim(): boolean {
    if (pendingRef.current) return false;
    pendingRef.current = true;
    setPending(true);
    return true;
  }

  function release() {
    pendingRef.current = false;
    setPending(false);
  }

  function passwordChanged() {
    // This device stays logged in, on /meny (FR-4).
    setPasswordOpen(false);
    announce(PASSWORD_CHANGED);
  }

  /** The session is gone: after the deletion, `/`; otherwise where the sheet says. */
  function gone(href: string) {
    // Stays pending: the page is leaving.
    reset();
    router.replace(href);
  }

  function finished(logout: Logout) {
    // Stays pending: the page is leaving, and a second press must send nothing.
    reset();
    router.replace(LANDING[logout]);
  }

  function fail(logout: Logout, message: string) {
    release();
    setFailed({ logout, message });
    announce(message);
  }

  async function send(logout: Logout) {
    if (!claim()) return;
    setFailed(null);

    const result = await SEND[logout]();
    // A 401 also counts as done: the session is already gone.
    if (result.kind === "ok" || isNotLoggedIn(result)) {
      finished(logout);
      return;
    }
    if (result.kind === "aborted") {
      release();
      return;
    }
    if (result.kind === "transport") {
      const game = await getGame();
      if (isNotLoggedIn(game)) {
        finished(logout);
        return;
      }
      fail(logout, TRANSPORT_MESSAGE);
      return;
    }
    fail(logout, result.error.message);
  }

  function startNewLife() {
    if (newLifeLocked || view === null) return;
    if (lifeOver) {
      playAgain();
      router.replace("/hjem");
      return;
    }
    setNewLifeFailed(null);
    setNewLifeDropped(false);
    setNewLifeOpen(true);
  }

  async function endEarly() {
    if (newLifeLocked || view === null) return;
    setNewLifeFailed(null);
    setNewLifeDropped(false);
    const outcome = await sendAction({ type: "end_early" }, view);
    if (outcome === "sent") {
      // Stays open: the page is leaving for the start screens.
      router.replace("/hjem");
    } else if (outcome === "logged-out") {
      router.replace(LOGGED_OUT_HREF);
    } else if (outcome === "refused" || outcome === "transport" || outcome === "dropped") {
      // Dropped: the game moved on (another device) or couldn't be checked; the client's
      // chrome line says which, and the player may confirm again.
      setNewLifeFailed(view.playthrough_id ?? "");
      setNewLifeDropped(outcome === "dropped");
    } else {
      // Busy, offline or aborted: nothing to say in the sheet.
      setNewLifeOpen(false);
    }
  }

  function confirmEverywhere() {
    setConfirmOpen(false);
    void send("everywhere");
  }

  // The status line: the menu's one flight first, then the nickname row's first GET while it
  // is out, and the reason the row stays locked if that GET failed.
  let status: string | null = null;
  if (pending) status = WAITING_FOR_ANSWER;
  else if (nickname === null && firstGame === "loading") status = LOADING_NICKNAME;
  else if (nickname === null && firstGame === "failed") status = NICKNAME_FAILED;
  else if (newLifeShown && newLifeOffline) status = OFFLINE_MESSAGE;
  else if (newLifeShown && game.pendingAction !== null) status = WAITING_FOR_ANSWER;
  // The sheet closed because the life changed under a failed end-early: its line moves here.
  // Only while the view is still that life: a new life (another device) drops the old line.
  else if (
    newLifeFailed !== null &&
    !newLifeActive &&
    game.chrome &&
    (view?.playthrough_id ?? "") === newLifeFailed
  )
    status = game.chrome;
  const describedBy = status === null ? undefined : statusId;
  // Locked rows read the status line; unlocked rows carry neither attribute.
  const lockedProps = pending
    ? { "aria-disabled": "true" as const, "aria-describedby": describedBy }
    : {};
  const newLifeProps = newLifeLocked
    ? { "aria-disabled": "true" as const, "aria-describedby": describedBy }
    : {};
  const nicknameLocked = pending || nickname === null;
  const nicknameProps = nicknameLocked
    ? { "aria-disabled": "true" as const, "aria-describedby": describedBy }
    : {};

  return (
    <div className={styles.menuPage}>
      <div className={styles.head}>
        <Link href="/hjem" className={styles.back} aria-label="Tilbake">
          <Icon name="back" />
        </Link>
        <h1 tabIndex={-1}>Meny</h1>
      </div>

      <ul className={styles.menu}>
        <li>
          <button
            type="button"
            className={styles.row}
            aria-haspopup="dialog"
            {...nicknameProps}
            onClick={() => {
              if (!nicknameLocked) setNicknameOpen(true);
            }}
          >
            <Icon name="user" />
            Kallenavn <span className={styles.value}>{nickname}</span>
          </button>
        </li>
        <li>
          <button
            type="button"
            className={styles.row}
            aria-haspopup="dialog"
            {...lockedProps}
            onClick={() => {
              if (!pendingRef.current) setPasswordOpen(true);
            }}
          >
            <Icon name="lock" />
            Endre passord
            <Icon name="chev" size="sm" className={styles.end} />
          </button>
        </li>
        <li>
          <Link
            href={ABOUT_NUMBERS_HREF}
            className={styles.row}
            {...lockedProps}
            onClick={(event) => {
              if (pendingRef.current) event.preventDefault();
            }}
          >
            <Icon name="about" />
            {ABOUT_NUMBERS_TITLE}
            <Icon name="chev" size="sm" className={styles.end} />
          </Link>
        </li>
        <li>
          <Link
            href="/personvern"
            className={styles.row}
            {...lockedProps}
            onClick={(event) => {
              if (pendingRef.current) event.preventDefault();
            }}
          >
            <Icon name="q" />
            Dette lagrer vi
            <Icon name="chev" size="sm" className={styles.end} />
          </Link>
        </li>
        {newLifeShown && (
          <li>
            <button
              type="button"
              className={styles.row}
              aria-haspopup={lifeOver ? undefined : "dialog"}
              {...newLifeProps}
              onClick={startNewLife}
            >
              <Icon name="past" />
              {NEW_LIFE_LABEL}
              <Icon name="chev" size="sm" className={styles.end} />
            </button>
          </li>
        )}
      </ul>

      <ul className={`${styles.menu} ${styles.group}`}>
        <li>
          <button
            type="button"
            className={styles.row}
            {...lockedProps}
            onClick={() => void send("here")}
          >
            Logg ut
          </button>
        </li>
        <li>
          <button
            type="button"
            className={styles.row}
            aria-haspopup="dialog"
            {...lockedProps}
            onClick={() => {
              if (!pendingRef.current) setConfirmOpen(true);
            }}
          >
            Logg ut på alle enheter
          </button>
        </li>
        <li>
          <button
            type="button"
            className={`${styles.row} ${styles.danger}`}
            aria-haspopup="dialog"
            {...lockedProps}
            onClick={() => {
              if (!pendingRef.current) setDeleteOpen(true);
            }}
          >
            Slett bruker
          </button>
        </li>
      </ul>

      {status && (
        <p id={statusId} className={styles.status}>
          {status}
        </p>
      )}

      {failed && (
        <div className={styles.failed}>
          <p className={styles.failedMessage}>{failed.message}</p>
          <Button variant="secondary" {...lockedProps} onClick={() => void send(failed.logout)}>
            Prøv igjen
          </Button>
        </div>
      )}

      <NicknameSheet
        open={nicknameOpen}
        nickname={nickname ?? ""}
        onClose={() => setNicknameOpen(false)}
        onSaved={nicknameSaved}
        onLoggedOut={loggedOut}
      />

      <ChangePasswordSheet
        open={passwordOpen}
        onClose={() => setPasswordOpen(false)}
        locked={pending}
        claim={claim}
        release={release}
        onChanged={passwordChanged}
        onLoggedOut={loggedOut}
      />

      <DeleteAccountSheet
        open={deleteOpen}
        onClose={() => setDeleteOpen(false)}
        locked={pending}
        claim={claim}
        release={release}
        onGone={gone}
      />

      <Sheet
        open={newLifeOpen && newLifeActive}
        onClose={() => {
          setNewLifeOpen(false);
          setNewLifeFailed(null);
        }}
        title={NEW_LIFE_TITLE}
        describedBy={newLifeId}
        lockedBy={endingEarly && !game.offline ? NEW_LIFE_CONFIRM_ID : undefined}
      >
        <p id={newLifeId}>{NEW_LIFE_TEXT}</p>
        <div className={styles.ask}>
          <Button
            id={NEW_LIFE_CONFIRM_ID}
            variant="danger"
            block
            saving={endingEarly}
            locked={!endingEarly && newLifeLocked}
            aria-describedby={!endingEarly && newLifeLocked ? describedBy : undefined}
            onClick={() => void endEarly()}
          >
            {endingEarly
              ? game.pendingAction?.stillTrying
                ? STILL_TRYING_MESSAGE
                : SAVING_MESSAGE
              : NEW_LIFE_CONFIRM}
          </Button>
          <Button
            variant="secondary"
            block
            locked={endingEarly}
            onClick={() => {
              if (endingEarly) return;
              setNewLifeOpen(false);
              setNewLifeFailed(null);
            }}
          >
            Avbryt
          </Button>
        </div>
        {endingEarly && game.pendingAction?.stillTrying ? (
          <ChromeLine className={styles.sheetChrome} onRetry={retryNow} />
        ) : (
          newLifeFailed !== null &&
          game.chrome && <ChromeLine className={styles.sheetChrome}>{game.chrome}</ChromeLine>
        )}
      </Sheet>

      <Sheet
        open={confirmOpen}
        onClose={() => setConfirmOpen(false)}
        title="Logge ut på alle enheter?"
        describedBy={everywhereId}
      >
        <p id={everywhereId}>Du må logge inn igjen overalt, også her.</p>
        <div className={styles.ask}>
          <Button variant="primary" block onClick={confirmEverywhere}>
            Logg ut overalt
          </Button>
          <Button variant="secondary" block onClick={() => setConfirmOpen(false)}>
            Avbryt
          </Button>
        </div>
      </Sheet>
    </div>
  );
}
