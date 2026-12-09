// The page session's epoch (AD-18). reset() aborts every request in flight, cancels every
// pending retry and starts a new epoch, so no response to a request sent before it is used
// after it. Logout, deletion and a completed sign-up or reset call it, and so does a 401 on
// a game route. A login and a completed password reset call `reset({ recap: true })`, so the
// game opens on the recap (Story 4.3). It clears the game store and the live region too, so
// nothing from an earlier player shows or is read out (Story 2.10). A caller announces its
// own message after reset(), never before.
import { clearAnnouncements } from "@/shared/ui/LiveRegion/announce";
import { clearStore } from "./store";

let epoch = 0;
const inFlight = new Set<AbortController>();
const hooks = new Set<() => void>();

export type TrackedRequest = {
  signal: AbortSignal;
  /** True once reset() has run since the request started. */
  stale: () => boolean;
  /** Stops tracking the request; call it when the request settles. */
  done: () => void;
};

/** Registers a request with the current epoch. Only shared/api/ calls this. */
export function beginRequest(): TrackedRequest {
  const controller = new AbortController();
  const startedIn = epoch;
  inFlight.add(controller);
  return {
    signal: controller.signal,
    stale: () => startedIn !== epoch,
    done: () => {
      inFlight.delete(controller);
    },
  };
}

/** The current epoch, for a caller that waits before it sends (a GET behind an action). */
export function currentEpoch(): number {
  return epoch;
}

/** Runs `hook` on every reset(), after the store is cleared: the game client cancels its
 *  retry timers there (Story 2.8). Only shared/api/ calls this. */
export function onReset(hook: () => void): void {
  hooks.add(hook);
}

export type ResetOptions = {
  /** A login or a completed password reset (Story 4.3): the first envelope after it raises
   *  the recap for an eligible life, whatever the break. */
  recap?: boolean;
};

export function reset(options: ResetOptions = {}): void {
  for (const controller of inFlight) controller.abort();
  inFlight.clear();
  epoch += 1;
  clearStore(options.recap ?? false);
  for (const hook of hooks) hook();
  clearAnnouncements();
}
