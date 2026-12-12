// Vitest setup for the unit project: Testing Library matchers, cleanup, and the parts of
// <dialog> that jsdom lacks (showModal, close, Esc). Focus moves around real sheets are
// checked in Playwright (AD-20).
import "@testing-library/jest-dom/vitest";
import { cleanup, configure } from "@testing-library/react";
import { afterEach } from "vitest";

// waitFor/findBy give up after 1000 ms by default, which a busy CI runner can pass after a
// typed amount and a click (#441). A longer limit only slows a test that would fail anyway.
configure({ asyncUtilTimeout: 3000 });

// The frames a test left pending (#492). A panel that pays moves focus in a
// requestAnimationFrame after the render, and a test can end before that frame runs.
// cleanup() unmounts the tree but can't cancel the frame, and jsdom keeps one window for
// every test in a file, so the frame ran in the next test: it focused that test's heading by
// id (the fallback when the field has left the page), between user.type's click and its
// first key, and the keys went to the heading. Every real frame is tracked here and cancelled
// when its test ends. Frames scheduled under vi.useFakeTimers() belong to the fake clock and
// are not tracked; they are dropped when the test goes back to real timers. The components
// keep their frames: when a loan is paid off, the panel unmounts and its frame must still
// move focus to the heading.
const pendingFrames = new Set<number>();
let cancelPendingFrames = () => {};

if (typeof window !== "undefined" && typeof window.requestAnimationFrame === "function") {
  const requestFrame = window.requestAnimationFrame.bind(window);
  const cancelFrame = window.cancelAnimationFrame.bind(window);
  cancelPendingFrames = () => {
    for (const id of pendingFrames) cancelFrame(id);
    pendingFrames.clear();
  };
  window.requestAnimationFrame = (callback: FrameRequestCallback): number => {
    const id = requestFrame((time) => {
      pendingFrames.delete(id);
      callback(time);
    });
    pendingFrames.add(id);
    return id;
  };
  window.cancelAnimationFrame = (id: number): void => {
    pendingFrames.delete(id);
    cancelFrame(id);
  };
}

afterEach(() => {
  cancelPendingFrames();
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
