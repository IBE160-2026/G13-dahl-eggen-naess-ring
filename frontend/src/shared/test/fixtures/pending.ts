// A pending action as the game store holds it (Story 2.8), for screen tests.
import type { GameAction } from "@/shared/api/client";
import type { PendingAction } from "@/shared/api/store";

export function pendingAction(action: GameAction, stillTrying = false): PendingAction {
  return {
    action,
    request: {
      request_id: "0b7f8a4e-1c2d-4e5f-8a9b-0c1d2e3f4a5b",
      playthrough_id: null,
      month: 1,
      action,
    },
    stillTrying,
  };
}
