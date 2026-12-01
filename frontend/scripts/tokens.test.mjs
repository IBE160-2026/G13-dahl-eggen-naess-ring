import { spawnSync } from "node:child_process";
import { readFileSync } from "node:fs";
import { resolve } from "node:path";
import { describe, expect, it } from "vitest";
import {
  buildTokens,
  DESIGN_PATH,
  isStale,
  readFrontmatter,
  TOKENS_PATH,
  TokenError,
} from "./tokens.mjs";

describe("tokens:check", () => {
  const design = readFileSync(DESIGN_PATH, "utf8");

  it("passes on the committed tokens.css", () => {
    const run = spawnSync(
      process.execPath,
      [resolve(TOKENS_PATH, "../../../../scripts/tokens.mjs"), "--check"],
      {
        encoding: "utf8",
      },
    );
    expect(run.stderr).toBe("");
    // Proves main() ran: a script that never reaches it also exits 0 with no stderr.
    expect(run.stdout).toContain("is up to date.");
    expect(run.status).toBe(0);
  });

  it("is stale when DESIGN.md's frontmatter changes, or the file is missing", () => {
    const current = readFileSync(TOKENS_PATH, "utf8");
    expect(isStale(design, current)).toBe(false);
    const changed = design.replace(/^(\s+canvas: )'#[0-9A-Fa-f]{6}'/m, "$1'#000000'");
    expect(changed).not.toBe(design);
    expect(isStale(changed, current)).toBe(true);
    expect(isStale(design, null)).toBe(true);
  });
});

const fixture = {
  colors: { ink: "#1A1C2A", "scene-hoodie": "#2B4CC4" },
  typography: {
    display: {
      fontFamily: "Bricolage Grotesque",
      fontSize: "60px",
      fontWeight: 800,
      lineHeight: 1.02,
      letterSpacing: "-0.03em",
    },
    marker: { fontFamily: "Kalam", fontSize: "15px", fontWeight: 700 },
  },
  rounded: { full: "9999px" },
  spacing: { 1: "4px", "gutter-mobile": "16px" },
  components: { "button-primary": { background: "{colors.coral}" } },
};

describe("buildTokens", () => {
  const css = buildTokens(fixture);

  it("maps colours to --color-*, and scene colours only to --sc-*", () => {
    expect(css).toContain("--color-ink: #1a1c2a;");
    expect(css).toContain("--sc-hoodie: #2b4cc4;");
    expect(css).not.toContain("--color-scene-hoodie");
  });

  it("maps rounded and spacing", () => {
    expect(css).toContain("--radius-full: 9999px;");
    expect(css).toContain("--space-1: 4px;");
    expect(css).toContain("--space-gutter-mobile: 16px;");
  });

  it("emits each typography key present, with the family as a font variable", () => {
    expect(css).toContain("--font-display-family: var(--font-bricolage);");
    expect(css).toContain("--font-display-size: 60px;");
    expect(css).toContain("--font-display-weight: 800;");
    expect(css).toContain("--font-display-line-height: 1.02;");
    expect(css).toContain("--font-display-letter-spacing: -0.03em;");
    expect(css).toContain("--font-marker-family: var(--font-kalam);");
  });

  it("skips typography keys that are missing", () => {
    expect(css).not.toContain("--font-marker-line-height");
    expect(css).not.toContain("--font-marker-letter-spacing");
  });

  it("does not emit components", () => {
    expect(css).not.toContain("button-primary");
  });

  it("is deterministic", () => {
    expect(buildTokens(fixture)).toBe(css);
  });

  it("fails on an unknown family", () => {
    const bad = { typography: { body: { fontFamily: "Comic Sans MS", fontSize: "15px" } } };
    expect(() => buildTokens(bad)).toThrow(TokenError);
  });

  it("fails on an unknown typography key", () => {
    expect(() =>
      buildTokens({ typography: { body: { fontFamily: "Kalam", textTransform: "uppercase" } } }),
    ).toThrow(TokenError);
  });

  it("fails on a non-scalar value", () => {
    expect(() => buildTokens({ colors: { ink: ["#000000"] } })).toThrow(TokenError);
    expect(() => buildTokens({ spacing: { 1: { px: 4 } } })).toThrow(TokenError);
    expect(() =>
      buildTokens({ typography: { body: { fontFamily: "Kalam", fontSize: { px: 15 } } } }),
    ).toThrow(TokenError);
  });
});

describe("readFrontmatter", () => {
  it("reads the YAML between the --- fences", () => {
    expect(readFrontmatter("---\ncolors:\n  ink: '#1A1C2A'\n---\n# Body\n")).toEqual({
      colors: { ink: "#1A1C2A" },
    });
  });

  it("fails without frontmatter", () => {
    expect(() => readFrontmatter("# No frontmatter\n")).toThrow(TokenError);
  });
});
