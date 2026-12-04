import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import { GateTop } from "./GateTop";

describe("GateTop", () => {
  it("shows the wordmark and «Meny» as a link to /meny in one header", () => {
    const { container } = render(<GateTop />);
    const header = container.querySelector("header");
    expect(header).toHaveTextContent("LifeMode");
    const menu = screen.getByRole("link", { name: "Meny" });
    expect(menu).toHaveAttribute("href", "/meny");
    expect(header).toContainElement(menu);
  });
});
