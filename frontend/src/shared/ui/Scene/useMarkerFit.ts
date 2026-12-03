"use client";

// The marker's fit rule (UX-DR7): Kalam at the `marker` size, unless the text needs more
// than two lines or holds a word wider than its 27 % box; then `marker-small`. A word still
// too wide there breaks with `overflow-wrap: break-word` and is never cut off. The class is set on the element
// directly, so measuring never waits for a render.
import { useLayoutEffect, type RefObject } from "react";

const MAX_LINES = 2;

function fits(element: HTMLElement): boolean {
  const lineHeight = parseFloat(getComputedStyle(element).lineHeight);
  // Lines are counted from the box, not the scroll height: Kalam's glyphs reach past a
  // line-height of 1 without adding a line.
  const tooTall = lineHeight > 0 && element.clientHeight > MAX_LINES * lineHeight + 1;
  // A word wider than the box only shows when it may not break: `break-word` would
  // otherwise split it and keep the scroll width inside the box.
  element.style.overflowWrap = "normal";
  const tooWide = element.scrollWidth > element.clientWidth + 1;
  element.style.overflowWrap = "";
  return !tooTall && !tooWide;
}

export function useMarkerFit(ref: RefObject<HTMLElement | null>, text: string, small: string) {
  useLayoutEffect(() => {
    const element = ref.current;
    if (!element) return;
    const check = () => {
      element.classList.remove(small);
      if (!fits(element)) element.classList.add(small);
    };
    check();
    // Kalam may load after the first measure; a check after cleanup is dropped.
    let live = true;
    void document.fonts?.ready.then(() => {
      if (live) check();
    });
    // The scene scales with the window; the box and the fit change with it.
    const observer = typeof ResizeObserver === "undefined" ? null : new ResizeObserver(check);
    if (observer && element.parentElement) observer.observe(element.parentElement);
    return () => {
      live = false;
      observer?.disconnect();
    };
  }, [ref, text, small]);
}
