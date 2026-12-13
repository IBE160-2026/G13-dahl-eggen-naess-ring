"use client";

// Surface 27, «Om tallene» (FR-40, UX-DR39; DESIGN «Choice row»; mockup V.tallene; Story 9.3).
// Every simplification the game discloses, D1-D26, grouped by theme: a round back link to the
// menu, the h1 and its lead, then one section per theme with its h2 and one native
// `<details>` per disclosure (the chevron and the short title; opened, the text). The texts
// are `GET /api/disclosures`, from the shown playthrough's library or the start versions
// (AD-13), fetched once as a plain read and kept in this page's state, never in the store.
// No tabs, so it opens over a full-screen gate. A lost answer shows the network line with
// «Prøv igjen»; a 401 goes to the login page. Only the lead, the back link's name, the
// loading line, the error and the month-end note are the client's words.
//
// #393 (the group's decision 2026-12-13): for the playtest, what is booked when a month ends
// (planned activities among it) never shows in «Hvorfor?» or «Tidligere valg»: `continue`
// books it and opens the next month, which empties the entries, in one action. Only after
// the groups have loaded, a last section, after the library's groups, says so in one closed row. It is
// a limit of the game, not one of the Rule Set's simplifications D1-D26, so it is not a
// library disclosure; it goes when the deferred fix lets the previous month be read.
import Link from "next/link";
import { useRouter } from "next/navigation";
import { useCallback, useEffect, useRef, useState } from "react";
import { getDisclosures, type ApiResult, type DisclosurePage } from "@/shared/api/client";
import { sessionEnded } from "@/shared/api/game";
import { ABOUT_NUMBERS_TITLE, LOGGED_OUT_HREF, TRANSPORT_MESSAGE } from "@/shared/api/messages";
import { ChromeLine } from "@/shared/ui/ChromeLine/ChromeLine";
import { Icon } from "@/shared/ui/Icon/Icon";
import { announce } from "@/shared/ui/LiveRegion/announce";
import styles from "./AboutNumbers.module.css";

export const ABOUT_NUMBERS_LEAD = "Dette gjør spillet enklere enn virkeligheten.";
export const ABOUT_NUMBERS_LOADING = "Henter forklaringene …";
export const BACK_TO_MENU = "Tilbake til menyen";
/** #393: the month-end note's section, title and text. A draft for the group. */
export const MONTH_END_HEADING = "Om forklaringene";
export const MONTH_END_TITLE = "Når en ny måned starter";
export const MONTH_END_TEXT =
  "«Hvorfor?» og «Tidligere valg» forklarer bare det som skjer i måneden du er i. Det som skjer når måneden er over, for eksempel aktivitetene du planla, vises ikke der. Pengene er likevel regnet med på kontoene dine.";

type Loaded =
  { kind: "loading" } | { kind: "ok"; page: DisclosurePage } | { kind: "failed"; message: string };

/** What the read's answer does: the page, the login page on a 401, else the error line. */
function settle(
  result: ApiResult<DisclosurePage>,
  setLoaded: (loaded: Loaded) => void,
  router: { replace: (href: string) => void },
): void {
  if (result.kind === "aborted") return;
  if (result.kind === "ok") {
    setLoaded({ kind: "ok", page: result.data });
    return;
  }
  if (result.kind === "refused" && result.status === 401) {
    sessionEnded();
    router.replace(LOGGED_OUT_HREF);
    return;
  }
  const message = result.kind === "refused" ? result.error.message : TRANSPORT_MESSAGE;
  setLoaded({ kind: "failed", message });
  announce(message);
}

export function AboutNumbers() {
  const router = useRouter();
  const [loaded, setLoaded] = useState<Loaded>({ kind: "loading" });
  // The read that is out: a retry aborts the one before it, and leaving aborts the last, so
  // an answer after the page left sets nothing and announces nothing.
  const flight = useRef<AbortController | null>(null);

  const read = useCallback(() => {
    flight.current?.abort();
    const controller = new AbortController();
    flight.current = controller;
    void getDisclosures(controller.signal).then((result) => settle(result, setLoaded, router));
  }, [router]);

  useEffect(() => {
    read();
    return () => flight.current?.abort();
  }, [read]);

  function retry() {
    setLoaded({ kind: "loading" });
    read();
  }

  return (
    <article className={styles.page}>
      <div className={styles.head}>
        <Link href="/meny" className={styles.back} aria-label={BACK_TO_MENU}>
          <Icon name="back" />
        </Link>
        <div className={styles.titles}>
          <h1 tabIndex={-1}>{ABOUT_NUMBERS_TITLE}</h1>
          <p className={styles.lead}>{ABOUT_NUMBERS_LEAD}</p>
        </div>
      </div>
      {loaded.kind === "loading" && <p className={styles.loading}>{ABOUT_NUMBERS_LOADING}</p>}
      {loaded.kind === "failed" && <ChromeLine onRetry={retry}>{loaded.message}</ChromeLine>}
      {loaded.kind === "ok" &&
        loaded.page.groups.map((group, index) => {
          const headingId = `about-group-${index}`;
          return (
            <section key={group.name} className={styles.group} aria-labelledby={headingId}>
              <h2 id={headingId} className={styles.groupHeading}>
                {group.name}
              </h2>
              <div className={styles.stack}>
                {group.items.map((item) => (
                  <details key={item.id} className={styles.row} data-disclosure={item.id}>
                    <summary>
                      <Icon name="chev" className={styles.chev} />
                      <span>{item.title}</span>
                    </summary>
                    <div className={styles.body}>
                      <p>{item.text}</p>
                    </div>
                  </details>
                ))}
              </div>
            </section>
          );
        })}
      {loaded.kind === "ok" && (
        <section className={styles.group} aria-labelledby="about-month-end">
          <h2 id="about-month-end" className={styles.groupHeading}>
            {MONTH_END_HEADING}
          </h2>
          <div className={styles.stack}>
            <details className={styles.row} data-note="month-end">
              <summary>
                <Icon name="chev" className={styles.chev} />
                <span>{MONTH_END_TITLE}</span>
              </summary>
              <div className={styles.body}>
                <p>{MONTH_END_TEXT}</p>
              </div>
            </details>
          </div>
        </section>
      )}
    </article>
  );
}
