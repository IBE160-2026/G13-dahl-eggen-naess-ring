"use client";

// The marker's fit rule (UX-DR7): Kalam at the `marker` size, unless the text needs more
// than two lines or overflows its 27 % box; then `marker-small`. Words break with
// `overflow-wrap: break-word` and are never cut off. The class is set on the element
// directly, so measuring never waits for a render.
import { useLayoutEffect, type RefObject } from "react";

const MAX_LINES = 2;

function fits(element: HTMLElement): boolean {
  const lineHeight = parseFloat(getComputedStyle(element).lineHeight);
  // Lines are counted from the box, not the scroll height: Kalam's glyphs reach past a
  // line-height of 1 without adding a line.
  const tooTall = lineHeight > 0 && element.clientHeight > MAX_LINES * lineHeight + 1;
  const tooWide = element.scrollWidth > element.clientWidth + 1;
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
    // The scene scales with the window; the box and the fit change with it.
    if (typeof ResizeObserver === "undefined") return;
    const observer = new ResizeObserver(check);
    if (element.parentElement) observer.observe(element.parentElement);
    void document.fonts?.ready.then(check);
    return () => observer.disconnect();
  }, [ref, text, small]);
}
