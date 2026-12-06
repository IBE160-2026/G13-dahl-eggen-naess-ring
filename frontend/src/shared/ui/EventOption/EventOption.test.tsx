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

  it("unavailable: aria-disabled with a lock, the reason as its description, no choice", async () => {
    const onChoose = vi.fn();
    render(
      <EventOption
        text="Reparere"
        amountText="−2 500 kr"
        saving={false}
        locked={false}
        unavailable
        reason="Mangler 2 500 kr"
        onChoose={onChoose}
      />,
    );
    const button = screen.getByRole("button", { name: "Reparere −2 500 kr" });
    expect(button).toHaveAttribute("aria-disabled", "true");
    expect(button).toHaveAccessibleDescription("Mangler 2 500 kr");
    expect(screen.getByText("Mangler 2 500 kr").id).toBe(button.getAttribute("aria-describedby"));
    expect(button.querySelector('[data-icon="lock"]')).not.toBeNull();
    await userEvent.setup().click(button);
    expect(onChoose).not.toHaveBeenCalled();
  });

  it("has no description and no lock while it can be chosen", () => {
    render(
      <EventOption
        text="La være"
        amountText="0 kr"
        saving={false}
        locked={false}
        onChoose={() => {}}
      />,
    );
    const button = screen.getByRole("button", { name: "La være 0 kr" });
    expect(button).not.toHaveAttribute("aria-describedby");
    expect(button.querySelector('[data-icon="lock"]')).toBeNull();
  });

  it("still trying: «Prøver fortsatt …» in the same place", () => {
    render(
      <EventOption
        text="Spar alt"
        amountText="10 000 kr spart"
        saving
        stillTrying
        locked
        onChoose={() => {}}
      />,
    );
    expect(screen.getByRole("button", { name: "Spar alt Prøver fortsatt …" })).toBeVisible();
  });

  it("offline: described by the bar as well as by its own reason", () => {
    render(
      <>
        <p id="bar">Ingen nett.</p>
        <EventOption
          text="Reparere"
          amountText="−2 500 kr"
          saving={false}
          locked
          unavailable
          reason="Mangler 2 500 kr"
          describedBy="bar"
          onChoose={() => {}}
        />
      </>,
    );
    expect(screen.getByRole("button", { name: /Reparere/ })).toHaveAccessibleDescription(
      "Mangler 2 500 kr Ingen nett.",
    );
  });
});
