// Focus for a control that goes away while it has focus and no gate change follows (#259).
// EXPERIENCE (Accessibility → Focus moves): «Prøv igjen» going away while focused, with no
// screen change, hands focus to the screen's h1; nothing re-renders the control that has
// focus without restoring it. A gate change is FocusManager's: it moves focus to the new h1.

/** A ref callback for a control that can be removed while focused, such as «Prøv igjen».
 *  If it has focus when React removes it and focus has fallen to <body>, the page's h1 gets
 *  focus. It relies on React 19 (checked on 19.3) running a removed node's ref cleanup while
 *  the node is still in the document, so the cleanup can tell whether it had focus; the move
 *  waits a microtask, until the node is gone. When the same commit changes the gate,
 *  FocusManager has usually focused the new h1 by then (store updates are synchronous), and
 *  the microtask leaves focus there. */
export function focusFallback(node: HTMLElement | null): (() => void) | undefined {
  if (!node) return undefined;
  return () => {
    if (document.activeElement !== node) return;
    queueMicrotask(() => {
      const active = document.activeElement;
      if (active && active !== document.body) return;
      const heading = document.querySelector<HTMLElement>("h1");
      if (!heading) return;
      if (!heading.hasAttribute("tabindex")) heading.tabIndex = -1;
      heading.focus();
    });
  };
}
