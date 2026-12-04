// The one way to speak to screen readers (AD-19, NFR-2). The root layout mounts the one
// polite live region; everything else calls announce(). No other element carries
// aria-live, role="status" or role="alert".

let region: HTMLElement | null = null;
let pending: string | null = null;
let flip = false;

/** Called by <LiveRegion /> when it mounts (element) and unmounts (null). */
export function attachLiveRegion(element: HTMLElement | null): void {
  region = element;
  if (region && pending !== null) {
    write(pending);
    pending = null;
  }
}

function write(message: string): void {
  if (!region) return;
  // The same text twice must still be read twice, so alternate a trailing no-break space:
  // the region's text changes on every call without a timer.
  flip = !flip;
  region.textContent = flip ? message : `${message} `;
}

export function announce(message: string): void {
  if (region) write(message);
  else pending = message;
}

/** Empties the region and drops a message not yet written. reset() calls it, so the last
 *  player's words (a gift amount, a result) never stay on a shared PC (Story 2.10). */
export function clearAnnouncements(): void {
  pending = null;
  if (region) region.textContent = "";
}
