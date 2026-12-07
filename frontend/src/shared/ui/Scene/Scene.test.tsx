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

  it("renders a sticker without href as text in the list, its icon hidden", () => {
    render(
      <Scene
        art="selfie"
        alt="Speilet"
        marker=""
        stickers={[
          { text: "Første jobb", icon: { name: "job", tone: "money-in" } },
          { text: "Konsert lørdag?", icon: { name: "msg", tone: "cobalt" } },
        ]}
      />,
    );
    expect(screen.queryByRole("link")).toBeNull();
    const items = screen.getAllByRole("listitem");
    expect(items.map((item) => item.textContent)).toEqual(["Første jobb", "Konsert lørdag?"]);
    const icons = screen.getAllByTestId("sticker-icon");
    expect(icons.map((icon) => icon.dataset.tone)).toEqual(["money-in", "cobalt"]);
    for (const icon of icons) {
      expect(icon).toHaveAttribute("aria-hidden", "true");
      expect(icon.querySelector("svg")).toHaveAttribute("data-icon");
    }
    const image = screen.getByRole("img");
    expect(image.contains(screen.getByTestId("scene-stickers"))).toBe(false);
    expect(screen.queryByTestId("scene-marker")).toBeNull();
  });

  it("names a link sticker with an icon by its text alone", () => {
    render(
      <Scene
        art="selfie"
        alt="Speilet"
        marker="Mak"
        stickers={[
          { href: "/jobb", text: "Jobb 14 t i uka", icon: { name: "job", tone: "money-in" } },
        ]}
      />,
    );
    const link = screen.getByRole("link", { name: "Jobb 14 t i uka" });
    expect(link).toHaveAttribute("href", "/jobb");
    expect(link.querySelector("[data-testid='sticker-icon']")).toHaveAttribute(
      "aria-hidden",
      "true",
    );
    expect(screen.getByRole("img").contains(link)).toBe(false);
  });

  it("leaves out a sticker with blank text, which nothing would name", () => {
    render(
      <Scene
        art="selfie"
        alt="Speilet"
        marker="Mak"
        stickers={[
          { href: "/jobb", text: " ", icon: { name: "job", tone: "money-in" } },
          { href: "/meldinger", text: "2 nye" },
        ]}
      />,
    );
    expect(screen.getAllByRole("link").map((link) => link.textContent)).toEqual(["2 nye"]);
  });

  it("has no sticker list when every sticker is blank", () => {
    render(<Scene art="selfie" alt="Speilet" marker="Mak" stickers={[{ text: "" }]} />);
    expect(screen.queryByTestId("scene-stickers")).toBeNull();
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
