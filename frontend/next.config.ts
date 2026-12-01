import type { NextConfig } from "next";
import { PHASE_DEVELOPMENT_SERVER } from "next/constants";

// A static CSP on every page (NFR-3, AD-12, AD-19): nothing loads from another origin.
// 'unsafe-inline' for scripts: static rendering injects inline bootstrap scripts, and a nonce
// would need dynamic rendering on every page. `next dev` also needs 'unsafe-eval'.
function contentSecurityPolicy(dev: boolean): string {
  return [
    "default-src 'self'",
    `script-src 'self' 'unsafe-inline'${dev ? " 'unsafe-eval'" : ""}`,
    "style-src 'self' 'unsafe-inline'",
    "img-src 'self' data:",
    "font-src 'self'",
    "connect-src 'self'",
    "object-src 'none'",
    "base-uri 'self'",
    "form-action 'self'",
    "frame-ancestors 'none'",
  ].join("; ");
}

export default function config(phase: string): NextConfig {
  const csp = contentSecurityPolicy(phase === PHASE_DEVELOPMENT_SERVER);
  return {
    output: "standalone",
    poweredByHeader: false,
    // Every path except /api (the backend's, AD-12). No rewrites or redirects.
    async headers() {
      return [
        {
          source: "/((?!api(?:/|$)).*)",
          headers: [{ key: "Content-Security-Policy", value: csp }],
        },
      ];
    },
  };
}
