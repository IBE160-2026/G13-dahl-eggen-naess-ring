import { render, screen, within } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import {
  APRIL_DONE_VIEW,
  HUB_VIEW,
  envelope,
  withSeenDisclosures,
} from "@/shared/test/fixtures/envelopes";
import { getGameAnswer, HjemStatus, reset, expectHub } from "./hjemStatusTestkit";

describe("/hjem, «Forenklet» (Story 9.3)", () => {
  it("shows the hub's first disclosure after «Denne måneden», and the seen ones behind its (i)", async () => {
    getGameAnswer.mockResolvedValue({ kind: "ok", data: envelope(APRIL_DONE_VIEW) });
    const { unmount } = render(<HjemStatus />);
    await expectHub("Hjem, april");
    const month = screen.getByRole("region", { name: "Denne måneden" });
    // The note sits after the month's section: the region keeps only the month's content, so
    // its «Skjønner» isn't one of the region's buttons (e2e penger.spec.ts counts them).
    expect(within(month).queryByRole("note")).toBeNull();
    expect(within(month).queryByRole("button", { name: "Skjønner" })).toBeNull();
    expect(screen.getByRole("note", { name: "Forenklet" })).toHaveAttribute(
      "data-disclosure",
      "D17",
    );
    expect(screen.queryByRole("button", { name: /^Forenklet:/ })).toBeNull();
    unmount();

    getGameAnswer.mockResolvedValue({
      kind: "ok",
      data: envelope(withSeenDisclosures(APRIL_DONE_VIEW, ["D17"])),
    });
    render(<HjemStatus />);
    await expectHub("Hjem, april");
    const again = screen.getByRole("region", { name: "Denne måneden" });
    expect(screen.getByRole("note", { name: "Forenklet" })).toHaveAttribute(
      "data-disclosure",
      "D16",
    );
    const info = within(again).getByRole("button", { name: "Forenklet: Kalenderen" });
    expect(info.parentElement).toBe(within(again).getByRole("heading", { level: 2 }).parentElement);
  });

  it("passes D14 (time stands still while away) to the recap screen", async () => {
    reset({ recap: true });
    getGameAnswer.mockResolvedValue({ kind: "ok", data: envelope(HUB_VIEW) });
    render(<HjemStatus />);
    await screen.findByRole("heading", { level: 1, name: HUB_VIEW.year!.recap!.heading });
    expect(screen.getByRole("note", { name: "Forenklet" })).toHaveAttribute(
      "data-disclosure",
      "D14",
    );
  });
});
