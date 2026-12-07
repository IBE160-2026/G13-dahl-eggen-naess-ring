import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi } from "vitest";
import { Button, buttonClassName } from "./Button";

describe("Button", () => {
  it("renders a link when given href", () => {
    render(
      <Button href="/ny-bruker" variant="primary">
        Lag bruker
      </Button>,
    );
    const link = screen.getByRole("link", { name: "Lag bruker" });
    expect(link).toHaveAttribute("href", "/ny-bruker");
    expect(screen.queryByRole("button")).toBeNull();
  });

  it("renders a type=button button without href, and calls onClick", async () => {
    const onClick = vi.fn();
    render(<Button onClick={onClick}>Prøv igjen</Button>);
    const button = screen.getByRole("button", { name: "Prøv igjen" });
    expect(button).toHaveAttribute("type", "button");
    await userEvent.click(button);
    expect(onClick).toHaveBeenCalledOnce();
  });

  it("keeps an explicit submit type", () => {
    render(<Button type="submit">Lagre</Button>);
    expect(screen.getByRole("button")).toHaveAttribute("type", "submit");
  });

  it("gives each variant its own class, secondary by default", () => {
    const names = (["primary", "secondary", "cta", "danger", "ghost"] as const).map((v) =>
      buttonClassName(v),
    );
    expect(new Set(names).size).toBe(5);
    expect(buttonClassName()).toBe(buttonClassName("secondary"));
    expect(buttonClassName("primary", true)).not.toBe(buttonClassName("primary"));
  });

  it("is aria-disabled and focusable while saving, and not otherwise", () => {
    const { rerender } = render(<Button variant="primary">Velg utseende</Button>);
    const button = screen.getByRole("button");
    expect(button).not.toHaveAttribute("aria-disabled");
    const resting = button.className;
    rerender(
      <Button variant="primary" saving className="extra">
        Lagrer …
      </Button>,
    );
    expect(button).toHaveAttribute("aria-disabled", "true");
    expect(button).not.toBeDisabled();
    expect(button).toHaveClass("extra");
    expect(button.className).not.toBe(`${resting} extra`);
  });

  it("is aria-disabled, focusable and described by its reason when locked", () => {
    render(
      <>
        <Button variant="primary" locked aria-describedby="why">
          Velg utseende
        </Button>
        <p id="why">Ingen nett.</p>
      </>,
    );
    const button = screen.getByRole("button", { name: "Velg utseende" });
    expect(button).toHaveAttribute("aria-disabled", "true");
    expect(button).not.toBeDisabled();
    expect(button).toHaveAccessibleDescription("Ingen nett.");
  });
});
