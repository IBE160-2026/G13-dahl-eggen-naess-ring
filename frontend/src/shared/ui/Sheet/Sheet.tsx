"use client";

// The sheet (DESIGN: Sheet; AD-19): a native modal <dialog> on paper, sliding up on mobile
// and centred from 768px, with a grab handle, a title, a round × and a 50% scrim.
// Focus moves in when it opens and back to the opener when it closes (or to the screen's
// heading if the opener is gone). The opener is the focused element, or the control just
// clicked when focus is on the page or on a container around that control: WebKit doesn't
// focus a clicked button, and focuses the nearest focusable ancestor instead, such as
// <main tabindex="-1"> (#269). Esc and a scrim click close it. Sheets are one level deep:
// a sheet never opens while another is open. `describedBy` names the body text a screen
// reader reads after the title when the sheet opens (#323): one id or a space-separated list,
// so a caller can point at its own elements without wrapping them. A sheet that is only a
// labelled form leaves it out.
// While `lockedBy` is set (a save is out) the player can't close it: Esc, × and the
// scrim do nothing.
import {
  useEffect,
  useId,
  useRef,
  type KeyboardEvent,
  type MouseEvent,
  type PointerEvent,
  type ReactNode,
} from "react";
import { Icon } from "../Icon/Icon";
import styles from "./Sheet.module.css";

type SheetProps = {
  open: boolean;
  /** Called when the sheet closes by Esc, the scrim, × or a parent setting open=false. */
  onClose: () => void;
  title: string;
  /** Id, or space-separated ids, of the text read with the title when the sheet opens
   * (`aria-describedby`). */
  describedBy?: string;
  /** The id of what says why the sheet can't be closed now, e.g. the button that reads
   *  «Lagrer …». Only the parent closes it while this is set. */
  lockedBy?: string;
  children: ReactNode;
};

let openSheet: HTMLDialogElement | null = null;

/** The control the current click landed on, for an opener WebKit didn't focus. It lives
 * only for that click's task, so a later open without a click never picks it up. */
let lastClicked: HTMLElement | null = null;

// One listener for the whole page, in the capture phase so it runs before the click opens
// anything; registered once, when the module loads in the browser. A click, not a press,
// so a screen reader's activation (a click with no pointer events) counts too.
if (typeof document !== "undefined") {
  document.addEventListener(
    "click",
    (event) => {
      const target = event.target instanceof Element ? event.target : null;
      const clicked = target?.closest<HTMLElement>("button, a[href], [tabindex]") ?? null;
      lastClicked = clicked;
      // React opens the sheet within the click's task; after it, the click is stale.
      setTimeout(() => {
        if (lastClicked === clicked) lastClicked = null;
      }, 0);
    },
    { capture: true },
  );
}

function isFocusable(element: Element | null): element is HTMLElement {
  return element instanceof HTMLElement && element.isConnected && element !== document.body;
}

/** The focused element, or the control just clicked when focus is on the page or on a
 * container around it. A control inside a sheet is never an opener (one level deep): its
 * sheet has closed. The click is read once. */
function currentOpener(): HTMLElement | null {
  const active = document.activeElement;
  const clicked = isFocusable(lastClicked) && !lastClicked.closest("dialog") ? lastClicked : null;
  lastClicked = null;
  if (!isFocusable(active)) return clicked;
  return clicked && active !== clicked && active.contains(clicked) ? clicked : active;
}

/** Where focus goes when the opener is gone: the screen's heading. */
function nearestHeading(): HTMLElement | null {
  const heading = document.querySelector<HTMLElement>("main h1") ?? document.querySelector("h1");
  if (heading && !heading.hasAttribute("tabindex")) heading.setAttribute("tabindex", "-1");
  return heading;
}

export function Sheet({ open, onClose, title, describedBy, lockedBy, children }: SheetProps) {
  const dialogRef = useRef<HTMLDialogElement>(null);
  const openerRef = useRef<HTMLElement | null>(null);
  const titleId = useId();
  const locked = lockedBy !== undefined;
  // Whether the current press started on the scrim (the dialog itself, outside the panel).
  const pressOnScrimRef = useRef(false);

  useEffect(() => {
    const dialog = dialogRef.current;
    if (!dialog) return;
    if (open && !dialog.open) {
      if (openSheet && openSheet !== dialog && openSheet.isConnected && openSheet.open) {
        console.error("Sheet: a sheet can't open over another sheet (one level deep).");
        return;
      }
      openerRef.current = currentOpener();
      dialog.showModal();
      openSheet = dialog;
    } else if (open && dialog.open) {
      // StrictMode re-runs effects: the cleanup below cleared openSheet, the sheet is still open.
      openSheet = dialog;
    } else if (!open && dialog.open) {
      dialog.close();
    }
  }, [open]);

  useEffect(() => {
    const dialog = dialogRef.current;
    return () => {
      if (openSheet === dialog) openSheet = null;
    };
  }, []);

  function handleClose() {
    // A browser may close it anyway (Android's back, pressed twice): it opens again.
    if (open && locked) {
      dialogRef.current?.showModal();
      return;
    }
    if (openSheet === dialogRef.current) openSheet = null;
    const opener = openerRef.current;
    openerRef.current = null;
    const target = opener && opener.isConnected ? opener : nearestHeading();
    target?.focus();
    onClose();
  }

  /** Stops Esc at the key: browsers honour a prevented `cancel` only the first times. */
  function handleKeyDown(event: KeyboardEvent<HTMLDialogElement>) {
    if (locked && event.key === "Escape") event.preventDefault();
  }

  function handlePointerDown(event: PointerEvent<HTMLDialogElement>) {
    pressOnScrimRef.current = event.target === event.currentTarget;
  }

  function handleClick(event: MouseEvent<HTMLDialogElement>) {
    // The dialog itself is only hit outside the inner panel: on the scrim. Both the press and
    // the click must land there, so a text drag that ends on the scrim doesn't close it.
    const onScrim = event.target === event.currentTarget && pressOnScrimRef.current;
    pressOnScrimRef.current = false;
    if (onScrim && !locked) dialogRef.current?.close();
  }

  return (
    <dialog
      ref={dialogRef}
      className={styles.sheet}
      aria-labelledby={titleId}
      aria-describedby={describedBy}
      onClose={handleClose}
      onCancel={(event) => {
        if (locked) event.preventDefault();
      }}
      onKeyDown={handleKeyDown}
      onPointerDown={handlePointerDown}
      onClick={handleClick}
    >
      <div className={styles.panel}>
        <div className={styles.grab} aria-hidden="true" />
        <div className={styles.head}>
          <h2 id={titleId} className={styles.title}>
            {title}
          </h2>
          <button
            type="button"
            className={styles.close}
            aria-label="Lukk"
            aria-disabled={locked ? "true" : undefined}
            aria-describedby={lockedBy}
            onClick={() => {
              if (!locked) dialogRef.current?.close();
            }}
          >
            <Icon name="x" />
          </button>
        </div>
        {children}
      </div>
    </dialog>
  );
}
