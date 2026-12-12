// Vitest setup for the unit project: Testing Library matchers, cleanup, and the parts of
// <dialog> that jsdom lacks (showModal, close, Esc). Focus moves around real sheets are
// checked in Playwright (AD-20).
import "@testing-library/jest-dom/vitest";
import { cleanup, configure } from "@testing-library/react";
import { afterEach } from "vitest";

// waitFor/findBy give up after 1000 ms by default, which a busy CI runner can pass after a
// typed amount and a click (#441). A longer limit only slows a test that would fail anyway.
configure({ asyncUtilTimeout: 3000 });

afterEach(() => {
  cleanup();
});

const FOCUSABLE = 'button, [href], input, select, textarea, [tabindex]:not([tabindex="-1"])';

if (typeof HTMLDialogElement !== "undefined" && !HTMLDialogElement.prototype.showModal) {
  HTMLDialogElement.prototype.showModal = function showModal(this: HTMLDialogElement) {
    this.setAttribute("open", "");
    this.querySelector<HTMLElement>(FOCUSABLE)?.focus();
  };
  HTMLDialogElement.prototype.show = function show(this: HTMLDialogElement) {
    this.setAttribute("open", "");
  };
  HTMLDialogElement.prototype.close = function close(this: HTMLDialogElement) {
    if (!this.hasAttribute("open")) return;
    this.removeAttribute("open");
    this.dispatchEvent(new Event("close"));
  };
  Object.defineProperty(HTMLDialogElement.prototype, "open", {
    configurable: true,
    get(this: HTMLDialogElement) {
      return this.hasAttribute("open");
    },
  });
  document.addEventListener("keydown", (event) => {
    if (event.key !== "Escape") return;
    const dialogs = [...document.querySelectorAll<HTMLDialogElement>("dialog[open]")];
    const top = dialogs.at(-1);
    if (!top) return;
    const cancel = new Event("cancel", { cancelable: true });
    if (top.dispatchEvent(cancel)) top.close();
  });
}
