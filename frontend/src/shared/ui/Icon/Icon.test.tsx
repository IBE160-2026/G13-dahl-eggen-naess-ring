import { render } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import { Icon } from "./Icon";

describe("Icon", () => {
  it("is hidden from assistive technology and not focusable", () => {
    const { container } = render(<Icon name="logo" />);
    const svg = container.querySelector("svg");
    expect(svg).toHaveAttribute("aria-hidden", "true");
    expect(svg).toHaveAttribute("focusable", "false");
    expect(svg).toHaveAttribute("data-icon", "logo");
  });

  it("draws the named symbol", () => {
    const { container } = render(<Icon name="arrow" />);
    expect(container.querySelector("path")).toHaveAttribute("d", "M5 12h14M13 6l6 6-6 6");
  });

  it("carries no colour of its own", () => {
    const { container } = render(<Icon name="logo" />);
    for (const element of container.querySelectorAll("*")) {
      expect(element.getAttribute("fill")).toBeNull();
      expect(element.getAttribute("stroke")).toBeNull();
    }
  });
});
