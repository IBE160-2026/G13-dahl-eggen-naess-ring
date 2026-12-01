"use client";

// The one polite live region, mounted once by the root layout. Write to it only through
// announce() in ./announce.ts.
import { useCallback } from "react";
import { attachLiveRegion } from "./announce";
import styles from "./LiveRegion.module.css";

export function LiveRegion() {
  const ref = useCallback((element: HTMLDivElement | null) => {
    attachLiveRegion(element);
  }, []);
  return <div ref={ref} className={styles.region} aria-live="polite" aria-atomic="true" />;
}
