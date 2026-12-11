import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import { PastChoiceNote } from "./PastChoiceNote";

const NOTE = { label: "Tidligere valg", text: "Du valgte «Låne Jonas pengene» i mai." };

describe("PastChoiceNote", () => {
  it("shows the history icon, the label and the sentence, read as «label: sentence»", () => {
    const { container } = render(<PastChoiceNote note={NOTE} />);
    const note = container.querySelector("[data-note='past-choice']");
    expect(note).not.toBeNull();
    expect(note).toHaveTextContent("Tidligere valg: Du valgte «Låne Jonas pengene» i mai.");
    expect(note!.textContent).toBe("Tidligere valg: Du valgte «Låne Jonas pengene» i mai.");
    expect(screen.getByText(NOTE.label)).toBeVisible();
    expect(screen.getByText(NOTE.text)).toBeVisible();
    // The icon is decorative.
    const icon = note!.querySelector("[data-icon='past']");
    expect(icon).not.toBeNull();
    expect(icon!.closest("[aria-hidden='true']")).not.toBeNull();
  });

  it("is no live region and announces nothing", () => {
    const { container } = render(<PastChoiceNote note={NOTE} />);
    expect(container.querySelector("[aria-live], [role='status'], [role='alert']")).toBeNull();
  });

  it("renders the compact form with the same text", () => {
    const { container } = render(<PastChoiceNote note={NOTE} compact />);
    const note = container.querySelector("[data-note='past-choice']");
    expect(note!.textContent).toBe("Tidligere valg: Du valgte «Låne Jonas pengene» i mai.");
    expect(note!.className).toMatch(/compact/);
  });

  it("renders nothing with no note", () => {
    const { container } = render(<PastChoiceNote note={null} />);
    expect(container).toBeEmptyDOMElement();
    const { container: other } = render(<PastChoiceNote note={undefined} compact />);
    expect(other).toBeEmptyDOMElement();
  });
});
