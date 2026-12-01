// Frontend lint (AD-19, AD-21; spine Tests convention). Checked by lint-selftest/.
import { existsSync, readdirSync } from "node:fs";
import { createRequire } from "node:module";
import { join } from "node:path";
import { defineConfig, globalIgnores } from "eslint/config";
import nextVitals from "eslint-config-next/core-web-vitals";
import nextTs from "eslint-config-next/typescript";
import lifemode from "./eslint/colour-rule.mjs";

const root = import.meta.dirname;
const require = createRequire(import.meta.url);

// One zone per slice folder in src/features/ (a missing folder means no slices yet).
const featuresDir = join(root, "src/features");
const slices = existsSync(featuresDir)
  ? readdirSync(featuresDir, { withFileTypes: true })
      .filter((entry) => entry.isDirectory())
      .map((entry) => entry.name)
  : [];

const zones = [
  ...slices.map((slice) => ({
    target: `./src/features/${slice}`,
    from: "./src/features",
    except: [`./${slice}`],
    message: "A slice imports only itself and shared (AD-21).",
  })),
  {
    target: "./src/shared",
    from: "./src/features",
    message: "shared never imports a slice (AD-21).",
  },
  { target: "./src/shared", from: "./src/app", message: "shared never imports app (AD-21)." },
  { target: "./src/features", from: "./src/app", message: "A slice never imports app (AD-21)." },
];

const FETCH_MESSAGE = "Only src/shared/api/ talks to the server (AD-18).";

export default defineConfig([
  ...nextVitals,
  ...nextTs,
  globalIgnores([
    ".next/**",
    "node_modules/**",
    "next-env.d.ts",
    "playwright-report/**",
    "test-results/**",
  ]),
  {
    files: ["src/**/*.{ts,tsx}"],
    settings: {
      "import/resolver": {
        [require.resolve("eslint-import-resolver-typescript")]: {
          project: join(root, "tsconfig.json"),
          alwaysTryTypes: true,
        },
      },
    },
    rules: {
      "import/no-restricted-paths": ["error", { basePath: root, zones }],
      "no-restricted-globals": [
        "error",
        { name: "fetch", message: FETCH_MESSAGE },
        { name: "XMLHttpRequest", message: FETCH_MESSAGE },
        { name: "EventSource", message: FETCH_MESSAGE },
      ],
      "no-restricted-properties": [
        "error",
        { object: "window", property: "fetch", message: FETCH_MESSAGE },
        { object: "globalThis", property: "fetch", message: FETCH_MESSAGE },
        { object: "self", property: "fetch", message: FETCH_MESSAGE },
      ],
    },
  },
  {
    files: ["src/shared/api/**"],
    rules: {
      "no-restricted-globals": "off",
      "no-restricted-properties": "off",
    },
  },
  {
    files: ["src/**/*.tsx"],
    plugins: { lifemode },
    rules: { "lifemode/no-colour-literals": "error" },
  },
  {
    files: ["src/**/*.svg"],
    plugins: { lifemode },
    processor: "lifemode/svg",
  },
  {
    files: ["src/**/*.svg/*.js"],
    plugins: { lifemode },
    rules: { "lifemode/no-colour-literals": "error" },
  },
]);
