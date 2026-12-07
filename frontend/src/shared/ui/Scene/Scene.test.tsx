import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import { DEFAULT_ROOM, ROOM_ALT } from "@/shared/test/fixtures/envelopes";
import { Scene, type RoomLayer } from "./Scene";

const LAG_VARS = ["--lag-moped", "--lag-lapp", "--lag-sprekk", "--sc-phone", "--sc-phone-shade"];

/** The room-layer variables the scene root sets, empty ones left out. */
function roomVars(root: HTMLElement): Record<string, string> {
  const vars: Record<string, string> = {};
  for (const name of LAG_VARS) {
    const value = root.style.getPropertyValue(name);
    if (value) vars[name] = value;
  }
  return vars;
}

function withLayer(layer: RoomLayer) {
  const layers = DEFAULT_ROOM.layers.map((l) => (l.layer === layer.layer ? layer : l));
  return { layers, alt: ROOM_ALT };
}

describe("Scene", () => {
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

  describe("room layers (FR-34, Story 8.1)", () => {
    it.each(["selfie", "glad"] as const)(
      "the %s scene has every named room group, each switched by its variable",
      (art) => {
        const { container } = render(<Scene art={art} alt="Speilet" marker="" />);
        for (const name of ["moped", "hjelm", "lapp", "sprekk"]) {
          const group = container.querySelector(`[data-group="sc-${art}-lag-${name}"]`);
          expect(group, name).not.toBeNull();
          expect(group?.getAttribute("class"), name).toBeTruthy();
        }
      },
    );

    it("a new life's room sets no layer: no moped, no card, a whole coral phone", () => {
      render(<Scene art="selfie" alt="Speilet" marker="Mak" room={DEFAULT_ROOM} />);
      expect(roomVars(screen.getByTestId("scene"))).toEqual({});
    });

    it.each([
      [{ layer: "moped", state: "none", picture: "none" }, {}],
      [{ layer: "moped", state: "owned", picture: "moped" }, { "--lag-moped": "inline" }],
      [{ layer: "licence", state: "none", picture: "none" }, {}],
      [{ layer: "licence", state: "moped", picture: "card" }, { "--lag-lapp": "inline" }],
      // The car licence reuses the card.
      [{ layer: "licence", state: "car", picture: "card" }, { "--lag-lapp": "inline" }],
      [{ layer: "phone", state: "whole", picture: "phone" }, {}],
      [
        { layer: "phone", state: "cracked", picture: "phone_cracked" },
        { "--lag-sprekk": "inline" },
      ],
      // A used phone is grey and has no crack.
      [
        { layer: "phone", state: "used", picture: "phone_used" },
        {
          "--sc-phone": "var(--sc-phone-used)",
          "--sc-phone-shade": "var(--sc-phone-used-shade)",
        },
      ],
      // A key the frontend doesn't know draws nothing.
      [{ layer: "phone", state: "golden", picture: "phone_gold" }, {}],
    ] as const)("%o sets %o on the scene root", (layer, vars) => {
      render(<Scene art="glad" alt="Speilet" marker="" room={withLayer(layer)} />);
      expect(roomVars(screen.getByTestId("scene"))).toEqual(vars);
    });

    it("the moped and the car licence together show the moped, the helmet and the card", () => {
      const room = {
        layers: [
          { layer: "moped", state: "owned", picture: "moped" },
          { layer: "licence", state: "car", picture: "card" },
          { layer: "phone", state: "whole", picture: "phone" },
        ],
        alt: "Mopeden står utenfor vinduet. Førerkortet henger på speilet. Mobilen er hel.",
      };
      render(<Scene art="selfie" alt="Speilet" marker="" room={room} look="look-3" />);
      const root = screen.getByTestId("scene");
      expect(roomVars(root)).toEqual({ "--lag-moped": "inline", "--lag-lapp": "inline" });
      // The look still dresses the figure beside the room.
      expect(root.style.getPropertyValue("--sc-hoodie")).toBe("var(--sc-look-3-hoodie)");
    });

    it("adds the room's text alternative after the scene's own", () => {
      render(<Scene art="selfie" alt="Speilet: Mak." marker="Mak" room={DEFAULT_ROOM} />);
      const images = screen.getAllByRole("img");
      expect(images).toHaveLength(1);
      expect(images[0]).toHaveAccessibleName(`Speilet: Mak. ${ROOM_ALT}`);
    });

    it("without a room keeps the scene's own alt", () => {
      render(<Scene art="selfie" alt="Speilet: Mak." marker="Mak" room={null} />);
      expect(screen.getByRole("img")).toHaveAccessibleName("Speilet: Mak.");
    });
  });
});
