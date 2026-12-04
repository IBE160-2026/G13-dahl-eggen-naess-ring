"use client";

// The one focus manager (AD-17, UX-DR41). A gate entering or leaving counts as a route
// change: focus moves to the new screen's h1, the title becomes «<screen> · LifeMode», and
// the change is announced in the one live region. The first gate after «Laster …» gets
// the title and focus without an announcement: nothing changed for the player yet. When a
// chrome line came with the change (a refusal), it is read after the heading: one
// announcement, so neither replaces the other.
import { useEffect, useRef, type ReactNode } from "react";
import { announce } from "@/shared/ui/LiveRegion/announce";

type FocusManagerProps = {
  /** Changes when the gate changes; a re-render with the same key moves nothing. */
  gateKey: string;
  /** The screen's name in the page title. */
  title: string;
  /** A line to read after the heading when the gate changes, such as a refusal. */
  message?: string | null;
  children: ReactNode;
};

export const TITLE_SUFFIX = " · LifeMode";

export function FocusManager({ gateKey, title, message, children }: FocusManagerProps) {
  const container = useRef<HTMLDivElement>(null);
  const shown = useRef<string | null>(null);

  // The gate owns the title while it is shown. The page's static metadata title («Hjem»)
  // can be committed again after this effect (seen in WebKit, #215), so a change to the
  // head's <title> is undone while the gate is in the document. Once the gate has left,
  // the next page's title stands. This effect is the one place that writes the title.
  useEffect(() => {
    // document.title reads back with ASCII whitespace stripped and collapsed, so compare
    // against that form: a heading with a double space would otherwise never match, and
    // every write would trigger the observer again without end.
    const wanted = `${title}${TITLE_SUFFIX}`.replace(/[\t\n\f\r ]+/g, " ").trim();
    const keep = () => {
      if (container.current?.isConnected && document.title !== wanted) document.title = wanted;
    };
    const observer = new MutationObserver(keep);
    observer.observe(document.head, { subtree: true, childList: true, characterData: true });
    keep();
    return () => observer.disconnect();
  }, [title]);

  useEffect(() => {
    if (shown.current === gateKey) return;
    const first = shown.current === null;
    shown.current = gateKey;
    const heading = container.current?.querySelector<HTMLElement>("h1");
    if (heading) {
      if (!heading.hasAttribute("tabindex")) heading.tabIndex = -1;
      heading.focus();
    }
    if (first) return;
    const name = heading?.textContent?.trim() || title;
    announce(message ? `${name}. ${message}` : name);
  }, [gateKey, title, message]);

  return <div ref={container}>{children}</div>;
}
