import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import { Scene } from "./Scene";

describe("Scene", () => {
  it.each(["selfie", "glad"] as const)(
    "the %s scene is one image named by its alt, which holds the marker",
    (art) => {
      render(
        <Scene
          art={art}
          alt="Speilbildet smiler: Litt av begge"
          marker="Litt av begge"
          look={undefined}
        />,
      );
      const images = screen.getAllByRole("img");
      expect(images).toHaveLength(1);
      expect(images[0]).toHaveAccessibleName("Speilbildet smiler: Litt av begge");
      expect(images[0].querySelector("svg")).toHaveAttribute("aria-hidden", "true");
      expect(screen.getByTestId("scene-marker")).toHaveTextContent("Litt av begge");
    },
  );

  it("draws every colour from a --sc-* token, with no fallback", () => {
    const { container } = render(
      <Scene art="selfie" alt="Speilet" marker="Mak" look={undefined} />,
    );
    const painted = container.querySelectorAll("[fill], [stroke]");
    expect(painted.length).toBeGreaterThan(50);
    for (const element of painted) {
      for (const name of ["fill", "stroke"]) {
        const value = element.getAttribute(name);
        if (value === null || value === "none") continue;
        expect(value).toMatch(/^var\(--sc-[a-z-]+\)$/);
      }
    }
  });

  it("sets the hoodie's two variables from the look's tokens", () => {
    render(<Scene art="selfie" alt="Speilet" marker="Mak" look="look-4" />);
    const scene = screen.getByTestId("scene");
    expect(scene.style.getPropertyValue("--sc-hoodie")).toBe("var(--sc-look-4-hoodie)");
    expect(scene.style.getPropertyValue("--sc-hoodie-shade")).toBe("var(--sc-look-4-shade)");
  });

  it.each([["look-9"], [""], [undefined]])("falls back to look-1 for %s", (look) => {
    render(<Scene art="glad" alt="Speilet" marker="Mak" look={look} />);
    const scene = screen.getByTestId("scene");
    expect(scene.style.getPropertyValue("--sc-hoodie")).toBe("var(--sc-look-1-hoodie)");
    expect(scene.style.getPropertyValue("--sc-hoodie-shade")).toBe("var(--sc-look-1-shade)");
  });

  it("gives each scene on a page its own clip path", () => {
    const { container } = render(
      <>
        <Scene art="selfie" alt="A" marker="" look={undefined} />
        <Scene art="glad" alt="B" marker="" look={undefined} />
      </>,
    );
    const ids = [...container.querySelectorAll("clipPath")].map((clip) => clip.id);
    expect(new Set(ids).size).toBe(2);
    for (const id of ids) {
      expect(container.querySelector(`[clip-path="url(#${id})"]`)).not.toBeNull();
    }
  });
});
