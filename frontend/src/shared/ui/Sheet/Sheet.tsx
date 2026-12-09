"use client";

// The sheet (DESIGN: Sheet; AD-19): a native modal <dialog> on paper, sliding up on mobile
// and centred from 768px, with a grab handle, a title, a round × and a 50% scrim.
// Focus moves in when it opens and back to the opener when it closes (or to the screen's
// heading if the opener is gone). Esc and a scrim click close it. Sheets are one level
// deep: a sheet never opens while another is open. `describedBy` names the body text a screen
// reader reads after the title when the sheet opens (#323): one id or a space-separated list,
// so a caller can point at its own elements without wrapping them. A sheet that is only a
// labelled form leaves it out.
import {
  useEffect,
  useId,
  useRef,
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
  children: ReactNode;
};

let openSheet: HTMLDialogElement | null = null;

function isFocusable(element: Element | null): element is HTMLElement {
  return element instanceof HTMLElement && element.isConnected && element !== document.body;
}

/** Where focus goes when the opener is gone: the screen's heading. */
function nearestHeading(): HTMLElement | null {
  const heading = document.querySelector<HTMLElement>("main h1") ?? document.querySelector("h1");
  if (heading && !heading.hasAttribute("tabindex")) heading.setAttribute("tabindex", "-1");
  return heading;
}

export function Sheet({ open, onClose, title, describedBy, children }: SheetProps) {
  const dialogRef = useRef<HTMLDialogElement>(null);
  const openerRef = useRef<HTMLElement | null>(null);
  const titleId = useId();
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
      const active = document.activeElement;
      openerRef.current = isFocusable(active) ? active : null;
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
    if (openSheet === dialogRef.current) openSheet = null;
    const opener = openerRef.current;
    openerRef.current = null;
    const target = opener && opener.isConnected ? opener : nearestHeading();
    target?.focus();
    onClose();
  }

  function handlePointerDown(event: PointerEvent<HTMLDialogElement>) {
    pressOnScrimRef.current = event.target === event.currentTarget;
  }

  function handleClick(event: MouseEvent<HTMLDialogElement>) {
    // The dialog itself is only hit outside the inner panel: on the scrim. Both the press and
    // the click must land there, so a text drag that ends on the scrim doesn't close it.
    const onScrim = event.target === event.currentTarget && pressOnScrimRef.current;
    pressOnScrimRef.current = false;
    if (onScrim) dialogRef.current?.close();
  }

  return (
    <dialog
      ref={dialogRef}
      className={styles.sheet}
      aria-labelledby={titleId}
      aria-describedby={describedBy}
      onClose={handleClose}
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
            onClick={() => dialogRef.current?.close()}
          >
            <Icon name="x" />
          </button>
        </div>
        {children}
      </div>
    </dialog>
  );
}
