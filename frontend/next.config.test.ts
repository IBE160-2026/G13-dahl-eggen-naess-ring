// The CSP's `source` (AD-12): every page, never /api. The e2e run can't see this, because
// Caddy sends /api to the backend before Next is asked.
// @ts-expect-error -- Next ships its path-to-regexp without types.
import { pathToRegexp } from "next/dist/compiled/path-to-regexp";
import { PHASE_DEVELOPMENT_SERVER, PHASE_PRODUCTION_SERVER } from "next/constants";
import { describe, expect, it } from "vitest";
import config from "./next.config";

async function cspRule(phase: string) {
  const rules = await config(phase).headers!();
  expect(rules).toHaveLength(1);
  const [rule] = rules;
  const csp = rule.headers.find((h) => h.key === "Content-Security-Policy")?.value;
  return { source: rule.source, csp: csp ?? "" };
}

describe("next.config headers", () => {
  it("matches every page path and no /api path", async () => {
    const { source } = await cspRule(PHASE_PRODUCTION_SERVER);
    const regex: RegExp = pathToRegexp(source, []);
    for (const path of ["/", "/finnes-ikke", "/ny-bruker", "/apiary"]) {
      expect(regex.test(path), path).toBe(true);
    }
    for (const path of ["/api", "/api/", "/api/health", "/api/game/actions"]) {
      expect(regex.test(path), path).toBe(false);
    }
  });

  it("allows 'unsafe-eval' only under next dev", async () => {
    expect((await cspRule(PHASE_PRODUCTION_SERVER)).csp).not.toContain("'unsafe-eval'");
    expect((await cspRule(PHASE_DEVELOPMENT_SERVER)).csp).toContain(
      "script-src 'self' 'unsafe-inline' 'unsafe-eval'",
    );
  });
});
