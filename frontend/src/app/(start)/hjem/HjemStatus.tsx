"use client";

// One GET /api/game on entry: 200 shows that the player is logged in, 401 goes to `/`.
import { useRouter } from "next/navigation";
import { useEffect, useRef, useState } from "react";
import { TRANSPORT_MESSAGE } from "@/features/account/messages";
import { getGame } from "@/shared/api/client";
import styles from "./HjemStatus.module.css";

type Status = "loading" | "logged-in" | "failed";

export function HjemStatus() {
  const router = useRouter();
  const [status, setStatus] = useState<Status>("loading");
  const started = useRef(false);

  useEffect(() => {
    // Once per page, also under React's development double effects.
    if (started.current) return;
    started.current = true;
    void getGame().then((result) => {
      if (result.kind === "ok") setStatus("logged-in");
      else if (result.kind === "refused" && result.status === 401) router.replace("/");
      else if (result.kind !== "aborted") setStatus("failed");
    });
  }, [router]);

  if (status === "logged-in") {
    return (
      <div className={styles.view}>
        <h1>Hjem</h1>
        <p>Du er logget inn.</p>
      </div>
    );
  }
  if (status === "failed") {
    return (
      <div className={styles.view}>
        <h1>Hjem</h1>
        <p>{TRANSPORT_MESSAGE}</p>
      </div>
    );
  }
  return <p className={styles.view}>Laster …</p>;
}
