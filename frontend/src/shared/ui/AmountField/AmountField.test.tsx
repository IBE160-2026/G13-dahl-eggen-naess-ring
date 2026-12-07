import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { useState } from "react";
import { describe, expect, it } from "vitest";
import { AmountField, parseAmount } from "./AmountField";

describe("parseAmount", () => {
  it.each([
    ["400", 400],
    [" 1 000 ", 1000],
    ["1 000", 1000],
    ["007", 7],
  ])("reads %j as %i kroner", (raw, amount) => {
    expect(parseAmount(raw)).toEqual({ ok: true, amount });
  });

  it.each([
    ["", "Skriv et beløp."],
    ["   ", "Skriv et beløp."],
    ["12,5", "Skriv beløpet i hele kroner, uten øre."],
    ["12.0", "Skriv beløpet i hele kroner, uten øre."],
    ["-5", "Skriv beløpet i hele kroner, uten øre."],
    ["abc", "Skriv beløpet i hele kroner, uten øre."],
  ])("refuses %j with its message", (raw, message) => {
    expect(parseAmount(raw)).toEqual({ ok: false, message });
  });
});

function Harness({ error = null }: { error?: string | null }) {
  const [value, setValue] = useState("");
  return (
    <AmountField
      label="Beløp å flytte"
      value={value}
      onChange={setValue}
      hint="Fra 1 kr til 9 000 kr"
      error={error}
    />
  );
}

describe("AmountField", () => {
  it("is a numeric text field labelled with what it does, with the hint linked", async () => {
    render(<Harness />);
    const field = screen.getByRole("textbox", { name: "Beløp å flytte" });
    expect(field).toHaveAttribute("inputmode", "numeric");
    expect(field).not.toHaveAttribute("aria-invalid");
    expect(field).toHaveAccessibleDescription("Fra 1 kr til 9 000 kr");
    await userEvent.type(field, "1 000");
    expect(field).toHaveValue("1 000");
  });

  it("marks an error and links it after the hint", () => {
    render(<Harness error="Skriv et beløp." />);
    const field = screen.getByRole("textbox", { name: "Beløp å flytte" });
    expect(field).toHaveAttribute("aria-invalid", "true");
    expect(field).toHaveAccessibleDescription("Fra 1 kr til 9 000 kr Skriv et beløp.");
  });
});
