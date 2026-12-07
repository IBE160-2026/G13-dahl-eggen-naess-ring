import { render, screen, waitFor } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import { focusFallback } from "./focusFallback";

vi.mock("@/shared/ui/LiveRegion/announce", () => ({ announce: () => {} }));

const { FocusManager } = await import("./FocusManager");

function page(gateKey: string, retry: boolean) {
  return (
    <FocusManager gateKey={gateKey} title={gateKey}>
      <h1>{gateKey}</h1>
      {retry && (
        <button type="button" ref={focusFallback}>
          Prøv igjen
        </button>
      )}
    </FocusManager>
  );
}

describe("focusFallback", () => {
  it("a gate change in the same commit leaves focus on the new gate's h1", async () => {
    const { rerender } = render(page("Hva gjør du?", true));
    screen.getByRole("button", { name: "Prøv igjen" }).focus();
    rerender(page("Hjem", false));
    await waitFor(() => expect(screen.getByRole("heading", { name: "Hjem" })).toHaveFocus());
    await Promise.resolve();
    expect(screen.getByRole("heading", { name: "Hjem" })).toHaveFocus();
  });

  it("keeps an h1's own tabindex", async () => {
    const { rerender } = render(
      <>
        <h1 tabIndex={0}>Hjem</h1>
        <button type="button" ref={focusFallback}>
          Prøv igjen
        </button>
      </>,
    );
    screen.getByRole("button", { name: "Prøv igjen" }).focus();
    rerender(<h1 tabIndex={0}>Hjem</h1>);
    await waitFor(() => expect(screen.getByRole("heading")).toHaveFocus());
    expect(screen.getByRole("heading")).toHaveAttribute("tabindex", "0");
  });
});
