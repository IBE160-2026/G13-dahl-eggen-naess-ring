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
});
