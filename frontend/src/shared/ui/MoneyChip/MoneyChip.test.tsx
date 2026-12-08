import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi } from "vitest";
import { MoneyChip } from "./MoneyChip";

describe("MoneyChip", () => {
  it("is read-only text with a hidden key when it has no sheet", () => {
    const { container } = render(<MoneyChip moneyKey="out" text="−9 000 kr brukt" />);
    expect(screen.queryByRole("button")).toBeNull();
    expect(container).toHaveTextContent("−9 000 kr brukt");
    const key = container.querySelector("[data-key]");
    expect(key).toHaveAttribute("data-key", "out");
    expect(key).toHaveAttribute("aria-hidden", "true");
  });

  it("is a button with an (i) that opens its sheet when it has one", async () => {
    const onInfo = vi.fn();
    render(<MoneyChip moneyKey="rate" text="+12 kr rente" onInfo={onInfo} />);
    const chip = screen.getByRole("button", { name: "+12 kr rente" });
    expect(chip).toHaveAttribute("aria-haspopup", "dialog");
    expect(chip.querySelector("[data-icon='info']")).not.toBeNull();
    expect(chip.querySelector("[data-key]")).toHaveAttribute("data-key", "rate");
    await userEvent.click(chip);
    expect(onInfo).toHaveBeenCalledOnce();
  });
});
