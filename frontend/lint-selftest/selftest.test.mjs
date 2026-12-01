// Lint self-test (AD-19, AD-21): copies src/ to a temporary folder, adds slices `a` and `b`,
// plants one violation of each kind and asserts that ESLint (or stylelint, for CSS) reports
// each with its expected rule. The real src/ stays clean, and the zones see real slice folders.
import { spawnSync } from "node:child_process";
import {
  cpSync,
  mkdirSync,
  mkdtempSync,
  realpathSync,
  rmSync,
  symlinkSync,
  writeFileSync,
} from "node:fs";
import { tmpdir } from "node:os";
import { dirname, join, relative } from "node:path";
import { afterAll, beforeAll, describe, expect, it } from "vitest";

const root = join(import.meta.dirname, "..");
const ESLINT = join(root, "node_modules/eslint/bin/eslint.js");
const STYLELINT = join(root, "node_modules/stylelint/bin/stylelint.mjs");
const NO_PATHS = "import/no-restricted-paths";
const GLOBALS = "no-restricted-globals";
const PROPERTIES = "no-restricted-properties";
const COLOUR = "lifemode/no-colour-literals";

// Clean files: the slices themselves, and fetch inside shared/api (allowed there).
const CLEAN = {
  "src/features/a/index.ts": 'export const a = "a";\n',
  "src/features/b/index.ts": 'export const b = "b";\n',
  "src/features/a/uses-shared.ts":
    'import { announce } from "@/shared/ui/LiveRegion/announce";\nexport const say = () => announce("Hei");\n',
  "src/shared/api/client.ts": "export const get = (path: string) => fetch(path);\n",
  // False-positive guards: token references, fragment references and aria text stay clean.
  "src/features/a/CleanColours.tsx": [
    "export const CleanColours = () => (",
    '  <svg aria-label="Sak #abc" viewBox="0 0 4 4">',
    '    <defs><linearGradient id="abc" /></defs>',
    '    <rect fill="var(--color-coral)" stroke="url(#abc)" style={{ color: "var(--color-ink)" }} />',
    `    <rect fill="url('#fade')" stroke='url("#bead")' />`,
    '    <use href="#abc" />',
    "  </svg>",
    ");",
    "",
  ].join("\n"),
  "src/features/a/clean.svg": [
    '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 4 4" aria-label="Sak #abc">',
    '  <defs><linearGradient id="abc"/></defs>',
    '  <rect width="4" height="4" fill="var(--color-coral)" stroke="url(#abc)"/>',
    '  <use href="#abc"/>',
    "</svg>",
    "",
  ].join("\n"),
};

// Planted file → the rule that must report it.
const PLANTED = {
  "src/features/a/feature-to-feature-relative.ts": [
    'import { b } from "../b";\nexport const x = b;\n',
    NO_PATHS,
  ],
  "src/features/a/feature-to-feature-alias.ts": [
    'import { b } from "@/features/b";\nexport const x = b;\n',
    NO_PATHS,
  ],
  "src/shared/shared-to-features.ts": [
    'import { a } from "@/features/a";\nexport const x = a;\n',
    NO_PATHS,
  ],
  "src/shared/shared-to-app.ts": [
    'import { ErrorView } from "@/app/ErrorView";\nexport const x = ErrorView;\n',
    NO_PATHS,
  ],
  "src/features/a/features-to-app.ts": [
    'import { ErrorView } from "../../app/ErrorView";\nexport const x = ErrorView;\n',
    NO_PATHS,
  ],
  "src/features/a/fetch-global.ts": ['export const f = () => fetch("/api/game");\n', GLOBALS],
  "src/features/a/xhr-global.ts": ["export const f = () => new XMLHttpRequest();\n", GLOBALS],
  "src/features/a/eventsource-global.ts": [
    'export const f = () => new EventSource("/api/x");\n',
    GLOBALS,
  ],
  "src/features/a/window-fetch.ts": [
    'export const f = () => window.fetch("/api/game");\n',
    PROPERTIES,
  ],
  "src/features/a/globalthis-fetch.ts": [
    'export const f = () => globalThis.fetch("/api/game");\n',
    PROPERTIES,
  ],
  "src/features/a/self-fetch.ts": ['export const f = () => self.fetch("/api/game");\n', PROPERTIES],
  "src/features/a/HexStyle.tsx": [
    'export const HexStyle = () => <div style={{ color: "#ff6f59" }} />;\n',
    COLOUR,
  ],
  "src/features/a/NamedFill.tsx": [
    'export const NamedFill = () => <svg aria-hidden="true"><rect fill="red" /></svg>;\n',
    COLOUR,
  ],
  "src/features/a/NamedStyle.tsx": [
    'export const NamedStyle = () => <div style={{ color: "red" }} />;\n',
    COLOUR,
  ],
  "src/features/a/ColourFunction.tsx": [
    'export const ColourFunction = () => <div style={{ background: "rgb(255 0 0)" }} />;\n',
    COLOUR,
  ],
  "src/features/a/hex.svg": [
    '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 4 4">\n  <rect width="4" height="4" fill="#FF6F59"/>\n</svg>\n',
    COLOUR,
  ],
  "src/features/a/named.svg": [
    '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 4 4">\n  <rect fill="red"/>\n</svg>\n',
    COLOUR,
  ],
  "src/features/a/function.svg": [
    '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 4 4">\n  <rect fill="rgb(255 0 0)"/>\n</svg>\n',
    COLOUR,
  ],
  "src/features/a/Hex.module.css": [".box {\n  color: #ff6f59;\n}\n", "color-no-hex"],
  "src/features/a/Named.module.css": [".box {\n  color: red;\n}\n", "color-named"],
  "src/features/a/Function.module.css": [
    ".box {\n  color: rgb(255 0 0);\n}\n",
    "function-disallowed-list",
  ],
};

let tmp;

function write(files) {
  for (const [path, content] of Object.entries(files)) {
    const target = join(tmp, path);
    mkdirSync(dirname(target), { recursive: true });
    writeFileSync(target, content);
  }
}

function eslint() {
  const run = spawnSync(process.execPath, [ESLINT, "--format", "json", "src"], {
    cwd: tmp,
    encoding: "utf8",
    maxBuffer: 64 * 1024 * 1024,
  });
  if (run.status !== 0 && run.status !== 1) throw new Error(`ESLint crashed:\n${run.stderr}`);
  return Object.fromEntries(
    JSON.parse(run.stdout).map((file) => [
      relative(tmp, file.filePath).split("\\").join("/"),
      file.messages.map((m) => m.ruleId ?? `fatal: ${m.message}`),
    ]),
  );
}

function stylelint() {
  const run = spawnSync(process.execPath, [STYLELINT, "--formatter", "json", "src/**/*.css"], {
    cwd: tmp,
    encoding: "utf8",
  });
  if (run.status !== 0 && run.status !== 2) throw new Error(`stylelint crashed:\n${run.stderr}`);
  const output = run.stdout.trim().startsWith("[") ? run.stdout : run.stderr;
  return Object.fromEntries(
    JSON.parse(output).map((file) => [
      relative(tmp, file.source).split("\\").join("/"),
      file.warnings.map((w) => w.rule),
    ]),
  );
}

function problems(results) {
  return Object.entries(results).filter(([, rules]) => rules.length > 0);
}

beforeAll(() => {
  // realpath: macOS reports /var/folders/… as /private/var/folders/… in lint output.
  tmp = realpathSync(mkdtempSync(join(tmpdir(), "lifemode-lint-selftest-")));
  cpSync(join(root, "src"), join(tmp, "src"), { recursive: true });
  cpSync(join(root, "eslint"), join(tmp, "eslint"), { recursive: true });
  for (const file of ["eslint.config.mjs", "tsconfig.json", "package.json", ".stylelintrc.json"]) {
    cpSync(join(root, file), join(tmp, file));
  }
  // A junction needs no Developer Mode or admin rights on Windows.
  symlinkSync(
    join(root, "node_modules"),
    join(tmp, "node_modules"),
    process.platform === "win32" ? "junction" : "dir",
  );
  write(CLEAN);
});

afterAll(() => {
  if (tmp) rmSync(tmp, { recursive: true, force: true });
});

describe("lint self-test", () => {
  it("starts from a clean baseline with two slices", () => {
    expect(problems(eslint())).toEqual([]);
    expect(problems(stylelint())).toEqual([]);
  });

  describe("each planted violation is reported", () => {
    let eslintResults;
    let stylelintResults;

    beforeAll(() => {
      write(
        Object.fromEntries(Object.entries(PLANTED).map(([path, [content]]) => [path, content])),
      );
      eslintResults = eslint();
      stylelintResults = stylelint();
    });

    for (const [path, [, rule]] of Object.entries(PLANTED)) {
      it(`${path} → ${rule}`, () => {
        const results = path.endsWith(".css") ? stylelintResults : eslintResults;
        expect(results[path] ?? []).toContain(rule);
      });
    }

    it("still leaves the clean files alone", () => {
      for (const path of Object.keys(CLEAN)) {
        expect(eslintResults[path] ?? []).toEqual([]);
      }
    });
  });
});
