import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi } from "vitest";
import type { PlayerView } from "@/shared/api/client";
import { OTHER_DEVICE_MESSAGE } from "@/shared/api/messages";
import {
  EVENT_ENVELOPE,
  EVENT_VIEW,
  HUB,
  HUB_VIEW,
  NEW_COPY,
  SETUP_ENVELOPE,
  envelope,
  withNewRows,
} from "@/shared/test/fixtures/envelopes";
import {
  GIFT_HEADING,
  getGameAnswer,
  postAction,
  announce,
  HjemStatus,
  reset,
  getSnapshot,
  expectHub,
} from "./hjemStatusTestkit";

describe("the recap (surface 24, Story 4.3)", () => {
  const RECAP = HUB_VIEW.year!.recap!;
  const LEFT_AT = "2026-12-02T09:00:00Z";

  /** The view left at `LEFT_AT`, answered `minutes` later by the server's clock. */
  function away(view: PlayerView, minutes: number) {
    const now = new Date(Date.parse(LEFT_AT) + minutes * 60_000).toISOString();
    return envelope({ ...view, last_action_at: LEFT_AT }, { server_time: now });
  }

  it("after a login: focus on «Hei igjen», its title, no tabs, the facts, then the hub", async () => {
    const user = userEvent.setup();
    reset({ recap: true });
    getGameAnswer.mockResolvedValue({ kind: "ok", data: envelope(HUB_VIEW) });
    render(<HjemStatus />);
    const h1 = await screen.findByRole("heading", { level: 1, name: RECAP.heading });
    expect(RECAP.heading).toBe("Hei igjen, Mak");
    expect(h1).toHaveFocus();
    expect(document.title).toBe("Hei igjen, Mak · LifeMode");
    expect(announce).not.toHaveBeenCalled();
    // Full screen: no tabs, «Meny» still reachable.
    expect(screen.queryByRole("navigation")).toBeNull();
    expect(screen.getByRole("link", { name: "Meny" })).toHaveAttribute("href", "/meny");
    expect(screen.getByText(RECAP.lead)).toBeInTheDocument();
    for (const fact of RECAP.facts) {
      expect(screen.getByText(fact.label)).toBeInTheDocument();
      expect(screen.getByText(fact.text, { normalizer: (text) => text })).toBeInTheDocument();
    }
    await user.click(screen.getByRole("button", { name: RECAP.continue_label }));
    await expectHub();
    expect(announce).toHaveBeenLastCalledWith(HUB.heading);
    expect(getSnapshot().session?.recapDue).toBe(false);
  });

  it("its button shows the hub with new messages unannounced: a load opens no month (Story 5.1)", async () => {
    const user = userEvent.setup();
    reset({ recap: true });
    getGameAnswer.mockResolvedValue({
      kind: "ok",
      data: envelope(withNewRows(HUB_VIEW, [NEW_COPY])),
    });
    render(<HjemStatus />);
    await screen.findByRole("heading", { level: 1, name: RECAP.heading });
    // Full screen: no pane and no tabs with a count, and nothing said about the phone.
    expect(screen.queryByRole("complementary", { name: "Mobilen" })).toBeNull();
    expect(screen.queryByRole("navigation")).toBeNull();
    expect(announce).not.toHaveBeenCalled();
    await user.click(screen.getByRole("button", { name: RECAP.continue_label }));
    await expectHub();
    // The month opened before this page: the hub's heading only, and the toast shows.
    expect(announce).toHaveBeenLastCalledWith(HUB.heading);
    expect(announce.mock.calls.some(([m]) => String(m).includes("Ny melding"))).toBe(false);
    expect(screen.getByTestId("message-toast")).toBeInTheDocument();
    expect(screen.getByRole("complementary", { name: "Mobilen" })).toBeInTheDocument();
  });

  it("its button leads to the gate behind it: the month's event", async () => {
    const user = userEvent.setup();
    reset({ recap: true });
    getGameAnswer.mockResolvedValue({ kind: "ok", data: EVENT_ENVELOPE });
    render(<HjemStatus />);
    await screen.findByRole("heading", { level: 1, name: RECAP.heading });
    await user.click(screen.getByRole("button", { name: EVENT_VIEW.year!.recap!.continue_label }));
    const h1 = await screen.findByRole("heading", { level: 1, name: "Hva gjør du?" });
    expect(h1).toHaveFocus();
    expect(announce).toHaveBeenLastCalledWith("Hva gjør du?");
  });

  it("a login during setup gives the setup step", async () => {
    reset({ recap: true });
    getGameAnswer.mockResolvedValue({ kind: "ok", data: SETUP_ENVELOPE });
    render(<HjemStatus />);
    await screen.findByRole("heading", { level: 1, name: GIFT_HEADING });
    expect(screen.queryByRole("heading", { name: RECAP.heading })).toBeNull();
  });

  it("a page load after a break of an hour opens on it; 59 minutes doesn't", async () => {
    getGameAnswer.mockResolvedValue({ kind: "ok", data: away(HUB_VIEW, 59) });
    const { unmount } = render(<HjemStatus />);
    await expectHub();
    unmount();
    reset();
    getGameAnswer.mockResolvedValue({ kind: "ok", data: away(HUB_VIEW, 60) });
    render(<HjemStatus />);
    await screen.findByRole("heading", { level: 1, name: RECAP.heading });
  });

  it("a view without `year.recap` shows the gate behind it, never the hub straight away", async () => {
    reset({ recap: true });
    const view = { ...EVENT_VIEW, year: { ...EVENT_VIEW.year!, recap: null } };
    getGameAnswer.mockResolvedValue({ kind: "ok", data: envelope(view) });
    render(<HjemStatus />);
    await screen.findByRole("heading", { level: 1, name: "Hva gjør du?" });
    expect(getSnapshot().session?.recapDue).toBe(true);
  });

  it("is still due after a visit to «Meny»", async () => {
    reset({ recap: true });
    getGameAnswer.mockResolvedValue({ kind: "ok", data: envelope(HUB_VIEW) });
    const { unmount } = render(<HjemStatus />);
    await screen.findByRole("heading", { level: 1, name: RECAP.heading });
    // /meny unmounts the game root; coming back loads the game again.
    unmount();
    render(<HjemStatus />);
    await screen.findByRole("heading", { level: 1, name: RECAP.heading });
    expect(getGameAnswer).toHaveBeenCalledTimes(2);
  });

  it("a tab return and an option after an hour: no POST, and the live region reads the recap heading", async () => {
    const user = userEvent.setup();
    let visibility: DocumentVisibilityState = "visible";
    const spy = vi.spyOn(document, "visibilityState", "get").mockImplementation(() => visibility);
    getGameAnswer.mockResolvedValueOnce({ kind: "ok", data: away(EVENT_VIEW, 5) });
    render(<HjemStatus />);
    await screen.findByRole("heading", { level: 1, name: "Hva gjør du?" });
    visibility = "hidden";
    document.dispatchEvent(new Event("visibilitychange"));
    visibility = "visible";
    document.dispatchEvent(new Event("visibilitychange"));
    getGameAnswer.mockResolvedValueOnce({ kind: "ok", data: away(EVENT_VIEW, 120) });
    await user.click(screen.getByRole("button", { name: /Leve med sprekkene/ }));
    const h1 = await screen.findByRole("heading", { level: 1, name: RECAP.heading });
    expect(h1).toHaveFocus();
    expect(postAction).not.toHaveBeenCalled();
    // The recap's heading replaced «Lagrer …»: no chrome line, no other-device notice.
    expect(announce).toHaveBeenLastCalledWith(RECAP.heading);
    expect(screen.queryByText(OTHER_DEVICE_MESSAGE)).toBeNull();
    spy.mockRestore();
  });
});
