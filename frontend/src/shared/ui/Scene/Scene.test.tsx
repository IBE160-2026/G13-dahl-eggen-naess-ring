import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import { Scene } from "./Scene";

describe("Scene", () => {
  it("renders stickers as real links with their text, outside the image", () => {
    render(
      <Scene
        art="selfie"
        alt="Speilet"
        marker="Mak"
        stickers={[
          { href: "/mobil", text: "2 nye" },
          { href: "/plan", text: "Planlegg 3 kvelder" },
        ]}
      />,
    );
    const image = screen.getByRole("img");
    const links = screen.getAllByRole("link");
    expect(links.map((link) => [link.textContent, link.getAttribute("href")])).toEqual([
      ["2 nye", "/mobil"],
      ["Planlegg 3 kvelder", "/plan"],
    ]);
    for (const link of links) expect(image.contains(link)).toBe(false);
  });

  it("has no sticker list without stickers", () => {
    render(<Scene art="selfie" alt="Speilet" marker="Mak" />);
    expect(screen.queryByTestId("scene-stickers")).toBeNull();
    expect(screen.queryByRole("link")).toBeNull();
  });

  it.each(["selfie", "glad"] as const)(
    "the %s scene is one image named by its alt, which holds the marker",
    (art) => {
      render(<Scene art={art} alt="Speilbildet smiler: Litt av begge" marker="Litt av begge" />);
      const images = screen.getAllByRole("img");
      expect(images).toHaveLength(1);
      expect(images[0]).toHaveAccessibleName("Speilbildet smiler: Litt av begge");
      expect(images[0].querySelector("svg")).toHaveAttribute("aria-hidden", "true");
      expect(screen.getByTestId("scene-marker")).toHaveTextContent("Litt av begge");
    },
  );

  it("draws every colour from a --sc-* token, with no fallback", () => {
    const { container } = render(<Scene art="selfie" alt="Speilet" marker="Mak" />);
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

  it("gives each scene on a page its own clip path", () => {
    const { container } = render(
      <>
        <Scene art="selfie" alt="A" marker="" />
        <Scene art="glad" alt="B" marker="" />
      </>,
    );
    const ids = [...container.querySelectorAll("clipPath")].map((clip) => clip.id);
    expect(new Set(ids).size).toBe(2);
    for (const id of ids) {
      expect(container.querySelector(`[clip-path="url(#${id})"]`)).not.toBeNull();
    }
  });

  it.each([
    ["look-3", "look-3"],
    ["look-6", "look-6"],
    [undefined, "look-1"],
    ["look-7", "look-1"],
    ["", "look-1"],
  ] as const)("look %s sets the hoodie vars of %s on the scene root", (look, shown) => {
    render(<Scene art="selfie" alt="Speilet" marker="Mak" look={look} />);
    const root = screen.getByTestId("scene");
    expect(root.style.getPropertyValue("--sc-hoodie")).toBe(`var(--sc-${shown}-hoodie)`);
    expect(root.style.getPropertyValue("--sc-hoodie-shade")).toBe(`var(--sc-${shown}-shade)`);
    expect(root.style.getPropertyValue("--sc-hoodie-line")).toBe("");
  });

  it("dims only when asked: the event's mirror (surface 12)", () => {
    const { rerender } = render(<Scene art="selfie" alt="Speilet" marker="Mak" />);
    expect(screen.getByTestId("scene")).not.toHaveAttribute("data-dim");
    rerender(<Scene art="selfie" alt="Speilet" marker="Mak" dim />);
    expect(screen.getByTestId("scene")).toHaveAttribute("data-dim", "true");
    // Still one image named by its alt.
    expect(screen.getAllByRole("img")).toHaveLength(1);
  });
});
