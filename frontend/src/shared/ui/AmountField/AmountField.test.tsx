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
    [`1${"0".repeat(21)}`, "Beløpet er for stort."],
    ["9007199254740992", "Beløpet er for stort."],
  ])("refuses %j with its message", (raw, message) => {
    expect(parseAmount(raw)).toEqual({ ok: false, message });
  });

  it("takes the largest amount that can be sent exactly", () => {
    expect(parseAmount("9 007 199 254 740 991")).toEqual({
      ok: true,
      amount: Number.MAX_SAFE_INTEGER,
    });
  });
});

function Harness({
  error = null,
  readOnly = false,
  start = "",
}: {
  error?: string | null;
  readOnly?: boolean;
  start?: string;
}) {
  const [value, setValue] = useState(start);
  return (
    <AmountField
      label="Beløp å flytte"
      value={value}
      onChange={setValue}
      hint="Fra 1 kr til 9 000 kr"
      error={error}
      readOnly={readOnly}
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

  it("read-only while saving: it keeps its text and takes no typing", async () => {
    render(<Harness readOnly start="400" />);
    const field = screen.getByRole("textbox", { name: "Beløp å flytte" });
    expect(field).toHaveAttribute("readonly");
    await userEvent.type(field, "5");
    expect(field).toHaveValue("400");
  });

  it("marks an error and links it after the hint", () => {
    render(<Harness error="Skriv et beløp." />);
    const field = screen.getByRole("textbox", { name: "Beløp å flytte" });
    expect(field).toHaveAttribute("aria-invalid", "true");
    expect(field).toHaveAccessibleDescription("Fra 1 kr til 9 000 kr Skriv et beløp.");
  });
});
