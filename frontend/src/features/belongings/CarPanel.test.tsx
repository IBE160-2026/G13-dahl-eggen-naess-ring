// The parents' car in the bank (Story 8.5, FR-30, UX-DR23, UX-DR31): what it shows from the
// view's `belongings.car`, what «Lån bilen» / «Slutt å låne» sends, the announcement after
// it, and the locks (offline, another action saving, the view's `locked`, month 60's
// reason). The sends are mocked.
import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, describe, expect, it, vi } from "vitest";
import type { GameAction, PlayerView } from "@/shared/api/client";
import type { PendingAction } from "@/shared/api/game";
import ciSiste from "@/shared/test/fixtures/views/ci-siste.json";
import { OFFLINE_BAR_ID } from "@/shared/ui/OfflineBar/OfflineBar";

const replace = vi.fn();
vi.mock("next/navigation", () => ({ useRouter: () => ({ replace }) }));

type Outcome = "sent" | "refused" | "logged-out";
const sendAction = vi.fn<(action: GameAction, view: PlayerView) => Promise<Outcome>>();
const retryNow = vi.fn();
vi.mock("@/shared/api/game", () => ({
  sendAction: (action: GameAction, view: PlayerView) => sendAction(action, view),
  retryNow: () => retryNow(),
}));

let snapshot: { envelope: unknown } = { envelope: null };
vi.mock("@/shared/api/store", () => ({ getSnapshot: () => snapshot }));

const announce = vi.fn<(message: string) => void>();
vi.mock("@/shared/ui/LiveRegion/announce", () => ({
  announce: (message: string) => announce(message),
  clearAnnouncements: () => {},
}));

const { CarPanel, CAR_BUTTON_ID } = await import("./CarPanel");

const NBSP = "\u00a0";
const VIEW = ciSiste as PlayerView;
type Car = NonNullable<NonNullable<PlayerView["belongings"]>["car"]>;

const CAR: Car = {
  name: "Bilen til mamma og pappa",
  description:
    "Du betaler bensinen selv når du låner bilen. Den kommer i tillegg til bussbilletten eller mopeden.",
  fuel_label: "Bensin i måneden",
  fuel: 658,
  fuel_text: `658${NBSP}kr`,
  borrowing: false,
  next_borrowing: false,
  status_text: "Du låner ikke bilen nå.",
  change_text: null,
  action_label: "Lån bilen",
  action_borrow: true,
  locked: false,
  locked_reason: null,
};
const STARTED: Car = {
  ...CAR,
  next_borrowing: true,
  change_text: "Du låner bilen fra mai.",
  action_label: "Slutt å låne",
  action_borrow: false,
};

function show(
  car: Car = CAR,
  {
    pending = null,
    offline = false,
    stillTrying = false,
  }: { pending?: PendingAction | null; offline?: boolean; stillTrying?: boolean } = {},
) {
  return render(
    <CarPanel
      view={VIEW}
      car={car}
      pendingAction={pending}
      offline={offline}
      savingId="other-saving"
      stillTrying={stillTrying}
    />,
  );
}

function pending(type: GameAction["type"]): PendingAction {
  return { action: { type } as GameAction, stillTrying: false } as PendingAction;
}

afterEach(() => {
  sendAction.mockReset();
  announce.mockReset();
  replace.mockReset();
  snapshot = { envelope: null };
});

describe("the car panel", () => {
  it("shows the car, its fuel and the month's state", () => {
    show();
    expect(screen.getByRole("heading", { level: 2, name: CAR.name })).toBeVisible();
    expect(screen.getByText(CAR.description)).toBeVisible();
    expect(screen.getByText("Bensin i måneden")).toBeVisible();
    // Testing Library normalizes the no-break space, so the row is matched by its text.
    expect(screen.getByText("Bensin i måneden").parentElement?.textContent).toBe(
      `Bensin i måneden658${NBSP}kr`,
    );
    expect(screen.getByText("Du låner ikke bilen nå.")).toBeVisible();
    expect(screen.getByRole("button", { name: "Lån bilen" })).not.toHaveAttribute("aria-disabled");
  });

  it("sends borrow_car with the view's value and announces the change", async () => {
    sendAction.mockResolvedValue("sent");
    snapshot = { envelope: { state: { belongings: { car: STARTED } } } };
    show();
    await userEvent.click(screen.getByRole("button", { name: "Lån bilen" }));
    expect(sendAction).toHaveBeenCalledWith({ type: "borrow_car", borrow: true }, VIEW);
    await waitFor(() => expect(announce).toHaveBeenCalledWith("Du låner bilen fra mai."));
  });

  it("shows a pick's month and offers to undo it", async () => {
    sendAction.mockResolvedValue("sent");
    snapshot = { envelope: { state: { belongings: { car: CAR } } } };
    show(STARTED);
    expect(screen.getByText("Du låner bilen fra mai.")).toBeVisible();
    await userEvent.click(screen.getByRole("button", { name: "Slutt å låne" }));
    expect(sendAction).toHaveBeenCalledWith({ type: "borrow_car", borrow: false }, VIEW);
    // Undone: no change line, so the state is announced.
    await waitFor(() => expect(announce).toHaveBeenCalledWith("Du låner ikke bilen nå."));
  });

  it("announces nothing on a refusal", async () => {
    sendAction.mockResolvedValue("refused");
    show();
    await userEvent.click(screen.getByRole("button", { name: "Lån bilen" }));
    expect(sendAction).toHaveBeenCalledOnce();
    expect(announce).not.toHaveBeenCalled();
  });

  it("goes to the logged-out page when the session is gone", async () => {
    sendAction.mockResolvedValue("logged-out");
    show();
    await userEvent.click(screen.getByRole("button", { name: "Lån bilen" }));
    await waitFor(() => expect(replace).toHaveBeenCalled());
  });

  it("is locked offline, described by the offline bar", async () => {
    show(CAR, { offline: true });
    const button = screen.getByRole("button", { name: "Lån bilen" });
    expect(button).toHaveAttribute("aria-disabled", "true");
    expect(button).toHaveAttribute("aria-describedby", OFFLINE_BAR_ID);
    await userEvent.click(button);
    expect(sendAction).not.toHaveBeenCalled();
  });

  it("is locked while another action saves, and reads Lagrer while its own does", async () => {
    const { unmount } = show(CAR, { pending: pending("transfer") });
    const other = screen.getByRole("button", { name: "Lån bilen" });
    expect(other).toHaveAttribute("aria-disabled", "true");
    expect(other).toHaveAttribute("aria-describedby", "other-saving");
    await userEvent.click(other);
    expect(sendAction).not.toHaveBeenCalled();
    unmount();
    show(CAR, { pending: pending("borrow_car") });
    const own = screen.getByRole("button", { name: /Lagrer/ });
    expect(own).toHaveAttribute("id", CAR_BUTTON_ID);
    expect(own).toHaveAttribute("aria-disabled", "true");
  });

  it("reads «Prøver fortsatt …» while its send is still trying, with «Prøv igjen» under it", async () => {
    show(CAR, { pending: pending("borrow_car"), stillTrying: true });
    expect(screen.getByRole("button", { name: "Prøver fortsatt …" })).toHaveAttribute(
      "id",
      CAR_BUTTON_ID,
    );
    await userEvent.click(screen.getByRole("button", { name: "Prøv igjen" }));
    expect(retryNow).toHaveBeenCalledTimes(1);
  });

  it("is locked when the view says so", async () => {
    show({ ...CAR, locked: true });
    const button = screen.getByRole("button", { name: "Lån bilen" });
    expect(button).toHaveAttribute("aria-disabled", "true");
    await userEvent.click(button);
    expect(sendAction).not.toHaveBeenCalled();
  });

  it("shows month 60's reason as the locked pill's meta line", async () => {
    const reason = "Siste måned. Endringer her gjelder fra neste måned, så de får ingen virkning.";
    show({ ...CAR, locked: true, locked_reason: reason });
    const button = screen.getByRole("button", { name: "Lån bilen" });
    expect(button).toHaveAttribute("aria-disabled", "true");
    expect(button).toHaveAccessibleDescription(reason);
    await userEvent.click(button);
    expect(sendAction).not.toHaveBeenCalled();
  });
});
