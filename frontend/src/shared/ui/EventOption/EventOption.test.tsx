import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi } from "vitest";
import { EventOption } from "./EventOption";

describe("EventOption", () => {
  it("is a button with the action and the kroner, and chooses on a tap", async () => {
    const onChoose = vi.fn();
    render(
      <EventOption
        text="Kjøp ny mobil"
        amountText="−9 490 kr"
        saving={false}
        locked={false}
        onChoose={onChoose}
      />,
    );
    const button = screen.getByRole("button", { name: "Kjøp ny mobil −9 490 kr" });
    expect(button).not.toHaveAttribute("aria-disabled");
    await userEvent.setup().click(button);
    expect(onChoose).toHaveBeenCalledOnce();
  });

  it("while saving: «Lagrer …» in place of the amount, aria-disabled, focus kept, no choice", async () => {
    const onChoose = vi.fn();
    render(
      <EventOption
        text="Spar alt"
        amountText="10 000 kr spart"
        saving
        locked
        onChoose={onChoose}
      />,
    );
    const button = screen.getByRole("button", { name: "Spar alt Lagrer …" });
    button.focus();
    expect(button).toHaveAttribute("aria-disabled", "true");
    expect(button).not.toBeDisabled();
    await userEvent.setup().click(button);
    expect(onChoose).not.toHaveBeenCalled();
    expect(button).toHaveFocus();
    expect(screen.queryByText("10 000 kr spart")).toBeNull();
  });
});
