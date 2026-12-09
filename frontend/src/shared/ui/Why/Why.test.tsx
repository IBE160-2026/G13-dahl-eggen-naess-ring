import { render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it } from "vitest";
import { Why, WHY_LABEL } from "./Why";

const LINES = [
  { text: "Banken betaler 2,87 % rente i året.", amount_text: null },
  { text: "I januar valgte du «Sett alt på sparekontoen».", amount_text: "+75 kr" },
  { text: "Resten", amount_text: "+38 kr" },
];

describe("Why", () => {
  it("starts closed, with the button naming its hidden panel", () => {
    render(<Why lines={LINES} />);
    const button = screen.getByRole("button", { name: WHY_LABEL });
    expect(button).toHaveAttribute("aria-expanded", "false");
    const panel = document.getElementById(button.getAttribute("aria-controls") ?? "");
    expect(panel).not.toBeNull();
    expect(panel).not.toBeVisible();
    expect(button.querySelector("[data-icon='q']")).not.toBeNull();
  });

  it("opens in place on a press, keeps focus on the button, and closes on the next", async () => {
    const user = userEvent.setup();
    render(<Why lines={LINES} />);
    const button = screen.getByRole("button", { name: WHY_LABEL });
    await user.click(button);
    expect(button).toHaveAttribute("aria-expanded", "true");
    expect(button).toHaveFocus();
    const panel = document.getElementById(button.getAttribute("aria-controls") ?? "");
    expect(panel).toBeVisible();
    const items = within(panel as HTMLElement).getAllByRole("listitem");
    expect(items.map((item) => item.textContent)).toEqual([
      "Banken betaler 2,87 % rente i året.",
      "I januar valgte du «Sett alt på sparekontoen»., +75 kr",
      "Resten, +38 kr",
    ]);
    await user.click(button);
    expect(button).toHaveAttribute("aria-expanded", "false");
    expect(button).toHaveFocus();
    expect(panel).not.toBeVisible();
  });

  it("toggles from the keyboard too", async () => {
    const user = userEvent.setup();
    render(<Why lines={LINES} compact />);
    await user.tab();
    const button = screen.getByRole("button", { name: WHY_LABEL });
    expect(button).toHaveFocus();
    await user.keyboard("{Enter}");
    expect(button).toHaveAttribute("aria-expanded", "true");
    await user.keyboard(" ");
    expect(button).toHaveAttribute("aria-expanded", "false");
    expect(button).toHaveFocus();
  });

  it("has no live region, so opening it announces nothing", async () => {
    const { container } = render(<Why lines={LINES} />);
    await userEvent.click(screen.getByRole("button", { name: WHY_LABEL }));
    expect(container.querySelector("[aria-live], [role='status'], [role='alert']")).toBeNull();
  });

  it("is described by the text it belongs to, and has no description without one", () => {
    render(
      <>
        <span id="row-text">Renter</span>
        <Why lines={LINES} compact describedBy="row-text" />
        <Why lines={LINES} />
      </>,
    );
    const [row, plain] = screen.getAllByRole("button", { name: WHY_LABEL });
    expect(row).toHaveAccessibleDescription("Renter");
    expect(plain).not.toHaveAttribute("aria-describedby");
  });

  it("shows nothing with nothing to explain", () => {
    const { container } = render(<Why lines={[]} />);
    expect(container).toBeEmptyDOMElement();
  });

  it("gives each control its own panel", () => {
    render(
      <>
        <Why lines={LINES} />
        <Why lines={LINES} compact />
      </>,
    );
    const [first, second] = screen.getAllByRole("button", { name: WHY_LABEL });
    expect(first.getAttribute("aria-controls")).not.toBe(second.getAttribute("aria-controls"));
  });
});
