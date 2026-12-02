"use client";

// Mounted on /, /logg-inn and /ny-bruker (AD-17, AD-18). One GET /api/game on entry, while
// the page stays usable: a 200 means the player is logged in, so the route is replaced with
// /hjem. A 401 or any failure leaves the page as it is, with no retry.
import { useRouter } from "next/navigation";
import { useEffect, useRef } from "react";
import { startEntryCheck } from "./entryCheckRequest";

export function EntryCheck() {
  const router = useRouter();
  const started = useRef(false);

  useEffect(() => {
    // Once per page, also under React's development double effects.
    if (started.current) return;
    started.current = true;
    void startEntryCheck().then((result) => {
      if (result.kind === "ok") router.replace("/hjem");
    });
  }, [router]);

  return null;
}
