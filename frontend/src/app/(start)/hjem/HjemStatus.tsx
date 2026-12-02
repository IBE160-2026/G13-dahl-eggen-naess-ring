"use client";

// One GET /api/game on entry: 200 shows that the player is logged in, and a 401 resets the
// client and goes to /logg-inn?utlogget=1 (AD-18, changed in Story 1.4). Another refusal shows
// the server's own message; only a transport failure asks the player to check the network.
import Link from "next/link";
import { useRouter } from "next/navigation";
import { useEffect, useRef, useState } from "react";
import { LOGGED_OUT_HREF, TRANSPORT_MESSAGE } from "@/features/account/messages";
import { getGame } from "@/shared/api/client";
import { reset } from "@/shared/api/reset";
import styles from "./HjemStatus.module.css";

type Status = { kind: "loading" } | { kind: "logged-in" } | { kind: "failed"; message: string };

export function HjemStatus() {
  const router = useRouter();
  const [status, setStatus] = useState<Status>({ kind: "loading" });
  const started = useRef(false);

  useEffect(() => {
    // Once per page, also under React's development double effects.
    if (started.current) return;
    started.current = true;
    void getGame().then((result) => {
      if (result.kind === "ok") setStatus({ kind: "logged-in" });
      else if (result.kind === "refused" && result.status === 401) {
        reset();
        router.replace(LOGGED_OUT_HREF);
      } else if (result.kind === "refused")
        setStatus({ kind: "failed", message: result.error.message });
      else if (result.kind === "transport")
        setStatus({ kind: "failed", message: TRANSPORT_MESSAGE });
    });
  }, [router]);

  if (status.kind === "logged-in") {
    return (
      <div className={styles.view}>
        <h1>Hjem</h1>
        <p>Du er logget inn.</p>
        <p>
          <Link href="/meny">Meny</Link>
        </p>
      </div>
    );
  }
  if (status.kind === "failed") {
    return (
      <div className={styles.view}>
        <h1>Hjem</h1>
        <p>{status.message}</p>
      </div>
    );
  }
  return <p className={styles.view}>Laster …</p>;
}
