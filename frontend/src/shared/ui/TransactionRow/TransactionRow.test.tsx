import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import { TransactionRow } from "./TransactionRow";

describe("TransactionRow", () => {
  it.each([
    ["in", "Lønn", "+8 457 kr"],
    ["out", "Hverdagsforbruk", "−6 343 kr"],
    ["rate", "Rente du har fått", "+12 kr"],
    ["move", "Flyttet til sparekontoen", "400 kr"],
  ] as const)("shows a %s row with its hidden key, text and amount", (key, text, amount) => {
    const { container } = render(
      <ul>
        <TransactionRow entryKey={key} text={text} amount={amount} />
      </ul>,
    );
    expect(screen.getByRole("listitem")).toHaveTextContent(`${text}${amount}`);
    const swatch = container.querySelector("[data-key]");
    expect(swatch).toHaveAttribute("data-key", key);
    expect(swatch).toHaveAttribute("aria-hidden", "true");
  });
});
