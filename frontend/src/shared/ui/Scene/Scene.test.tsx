import { render, screen } from "@testing-library/react";
import { describe, expect, expectTypeOf, it } from "vitest";
import { ROOM, ROOM_ALT } from "@/shared/test/fixtures/envelopes";
import { PICTURES, Scene, type RoomLayer, type RoomPicture, type SceneRoom } from "./Scene";
import styles from "./Scene.module.css";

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
  const layers = ROOM.layers.map((l) => (l.layer === layer.layer ? layer : l));
  return { layers, alt: ROOM_ALT };
}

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

  describe("room layers (FR-34, Story 8.1)", () => {
    it.each(["selfie", "glad"] as const)(
      "the %s scene has every named room group, each switched by its variable",
      (art) => {
        const { container } = render(<Scene art={art} alt="Speilet" marker="" />);
        // The helmet comes with the moped; each class reads its own `--lag-*` variable.
        const classes = {
          moped: styles.lagMoped,
          hjelm: styles.lagMoped,
          lapp: styles.lagLapp,
          sprekk: styles.lagSprekk,
        };
        for (const [name, className] of Object.entries(classes)) {
          const group = container.querySelector(`[data-group="sc-${art}-lag-${name}"]`);
          expect(group, name).not.toBeNull();
          expect(className, name).toBeTruthy();
          expect(group?.classList.contains(className), name).toBe(true);
        }
      },
    );

    it("a new life's room sets no layer: no moped, no card, a whole coral phone", () => {
      render(<Scene art="selfie" alt="Speilet" marker="Mak" room={ROOM} />);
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
      // A key the frontend doesn't know (a newer backend's) draws nothing.
      [{ layer: "phone", state: "golden", picture: "phone_gold" as RoomPicture }, {}],
    ] as const)("%o sets %o on the scene root", (layer, vars) => {
      render(<Scene art="glad" alt="Speilet" marker="" room={withLayer(layer)} />);
      expect(roomVars(screen.getByTestId("scene"))).toEqual(vars);
    });

    it("draws exactly the picture keys the API names, the backend's ROOM_PICTURES (issue 288)", () => {
      // tsc already refuses a missing or extra key in `PICTURES`; this pins the API side.
      expectTypeOf<keyof typeof PICTURES>().toEqualTypeOf<RoomPicture>();
      expectTypeOf<RoomLayer["picture"]>().toEqualTypeOf<
        "none" | "moped" | "card" | "phone" | "phone_cracked" | "phone_used"
      >();
      expect(Object.keys(PICTURES).sort()).toEqual(
        ["card", "moped", "none", "phone", "phone_cracked", "phone_used"].sort(),
      );
    });

    it("the moped and the car licence together show the moped, the helmet and the card", () => {
      const room: SceneRoom = {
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
      render(<Scene art="selfie" alt="Speilet: Mak." marker="Mak" room={ROOM} />);
      const images = screen.getAllByRole("img");
      expect(images).toHaveLength(1);
      expect(images[0]).toHaveAccessibleName(`Speilet: Mak. ${ROOM_ALT}`);
    });

    it("ends a scene alt with no full stop before the room's, so they read as two sentences", () => {
      render(<Scene art="glad" alt="Speilbildet smiler: Spart" marker="Spart" room={ROOM} />);
      expect(screen.getByRole("img")).toHaveAccessibleName(
        `Speilbildet smiler: Spart. ${ROOM_ALT}`,
      );
    });

    it.each([
      ["Hun sa: «Hei!»", "Hun sa: «Hei!»"],
      ["Mobilen (sprukket.)", "Mobilen (sprukket.)"],
      ["Speilbildet smiler: «Kino»", "Speilbildet smiler: «Kino»."],
      ["Mobilen (sprukket)", "Mobilen (sprukket)."],
      ["Hun nølte…", "Hun nølte…"],
      ["(Hun sa: «Hei.»)", "(Hun sa: «Hei.»)"],
      ["Hun sa 'Hei!'", "Hun sa 'Hei!'"],
    ])("ends %j as a sentence once, also after a closing quote or bracket", (alt, head) => {
      render(<Scene art="glad" alt={alt} marker="Spart" room={ROOM} />);
      expect(screen.getByRole("img")).toHaveAccessibleName(`${head} ${ROOM_ALT}`);
    });

    it("without a room keeps the scene's own alt", () => {
      render(<Scene art="selfie" alt="Speilet: Mak." marker="Mak" room={null} />);
      expect(screen.getByRole("img")).toHaveAccessibleName("Speilet: Mak.");
    });
  });
});
