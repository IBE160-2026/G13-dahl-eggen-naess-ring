"use client";

// Surface 26, «Meny» (FR-5, UX-DR33; mockup V.meny). Story 1.4 builds the information row and
// the two logouts; the nickname, password, new life and deletion rows come with their stories.
// /meny is a game route: it checks the session once on load, and a 401 ends on the login page.
// A logout is single-flight and never retried by itself (AD-18). A lost answer is never taken
// as done: one GET /api/game decides, and only a 401 counts as logged out.
import Link from "next/link";
import { useRouter } from "next/navigation";
import { useEffect, useRef, useState } from "react";
import {
  getGame,
  logOut,
  logOutEverywhere,
  type ApiResult,
  type ErrorEnvelope,
  type GameErrorEnvelope,
} from "@/shared/api/client";
import { reset } from "@/shared/api/reset";
import { Button } from "@/shared/ui/Button/Button";
import { Icon } from "@/shared/ui/Icon/Icon";
import { announce } from "@/shared/ui/LiveRegion/announce";
import { Sheet } from "@/shared/ui/Sheet/Sheet";
import { LOGGED_OUT_HREF, TRANSPORT_MESSAGE } from "./messages";
import styles from "./MenuActions.module.css";

type Logout = "here" | "everywhere";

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
  const [pending, setPending] = useState(false);
  const pendingRef = useRef(false);
  const [failed, setFailed] = useState<{ logout: Logout; message: string } | null>(null);
  const started = useRef(false);

  useEffect(() => {
    // The game route's session check, once per page (also under development double effects).
    if (started.current) return;
    started.current = true;
    void getGame().then((result) => {
      if (isNotLoggedIn(result)) {
        reset();
        router.replace(LOGGED_OUT_HREF);
      }
    });
  }, [router]);

  function finished(logout: Logout) {
    // Stays pending: the page is leaving, and a second press must send nothing.
    reset();
    router.replace(LANDING[logout]);
  }

  function fail(logout: Logout, message: string) {
    pendingRef.current = false;
    setPending(false);
    setFailed({ logout, message });
    announce(message);
  }

  async function send(logout: Logout) {
    if (pendingRef.current) return;
    pendingRef.current = true;
    setPending(true);
    setFailed(null);

    const result = await SEND[logout]();
    // A 401 also counts as done: the session is already gone.
    if (result.kind === "ok" || isNotLoggedIn(result)) {
      finished(logout);
      return;
    }
    if (result.kind === "aborted") {
      pendingRef.current = false;
      setPending(false);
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

  function confirmEverywhere() {
    setConfirmOpen(false);
    void send("everywhere");
  }

  const locked = pending ? ("true" as const) : undefined;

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
          <Link href="/personvern" className={styles.row}>
            <Icon name="q" />
            Dette lagrer vi
            <Icon name="chev" size="sm" className={styles.end} />
          </Link>
        </li>
      </ul>

      <ul className={`${styles.menu} ${styles.group}`}>
        <li>
          <button
            type="button"
            className={styles.row}
            aria-disabled={locked}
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
            aria-disabled={locked}
            onClick={() => {
              if (!pendingRef.current) setConfirmOpen(true);
            }}
          >
            Logg ut på alle enheter
          </button>
        </li>
      </ul>

      {failed && (
        <div className={styles.failed}>
          <p className={styles.failedMessage}>{failed.message}</p>
          <Button
            variant="secondary"
            aria-disabled={locked}
            onClick={() => void send(failed.logout)}
          >
            Prøv igjen
          </Button>
        </div>
      )}

      <Sheet
        open={confirmOpen}
        onClose={() => setConfirmOpen(false)}
        title="Logge ut på alle enheter?"
      >
        <p>Du må logge inn igjen overalt, også her.</p>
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
