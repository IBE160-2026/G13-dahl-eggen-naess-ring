import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import { TransactionRow } from "./TransactionRow";

const NOTE = { label: "Tidligere valg", text: "Du valgte «Låne Jonas pengene» i mai." };
const NOTE_READ = "Tidligere valg: Du valgte «Låne Jonas pengene» i mai.";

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

  it("shows the compact «Tidligere valg» note under its line, before «Hvorfor?»", () => {
    const why = [{ text: "I mars valgte du «Ta Premium».", amount_text: null }];
    const { container } = render(
      <ul>
        <TransactionRow
          entryKey="out"
          text="Abonnement"
          amount="−139 kr"
          why={why}
          earlier={NOTE}
        />
      </ul>,
    );
    const note = container.querySelector("[data-note='past-choice']")!;
    expect(note.textContent).toBe(NOTE_READ);
    expect(note.className).toMatch(/compact/);
    const button = screen.getByRole("button", { name: "Hvorfor?" });
    expect(note.compareDocumentPosition(button) & Node.DOCUMENT_POSITION_FOLLOWING).toBeTruthy();
  });

  it("shows no note without one", () => {
    const { container } = render(
      <ul>
        <TransactionRow entryKey="in" text="Lønn" amount="+8 457 kr" earlier={null} />
      </ul>,
    );
    expect(container.querySelector("[data-note='past-choice']")).toBeNull();
  });
});
