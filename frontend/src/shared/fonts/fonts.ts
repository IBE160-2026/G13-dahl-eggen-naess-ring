// The two self-hosted families (AD-19, NFR-3), set on <html> as --font-bricolage and
// --font-kalam. tokens.css points every typography token at one of them.
// Each family is split into latin and latin-ext files (copied once from Fontsource; licence
// in OFL.txt). next/font/local writes no unicode-range, so the latin file is listed last:
// the browser checks the last face first and falls back to latin-ext for the rest.
import localFont from "next/font/local";

export const bricolage = localFont({
  src: [
    { path: "./bricolage-grotesque-latin-ext-wght.woff2", weight: "400 800", style: "normal" },
    { path: "./bricolage-grotesque-latin-wght.woff2", weight: "400 800", style: "normal" },
  ],
  variable: "--font-bricolage",
  display: "swap",
  fallback: ["ui-sans-serif", "system-ui", "sans-serif"],
});

export const kalam = localFont({
  src: [
    { path: "./kalam-latin-ext-700.woff2", weight: "700", style: "normal" },
    { path: "./kalam-latin-700.woff2", weight: "700", style: "normal" },
  ],
  variable: "--font-kalam",
  // Only the marker uses it, and surface 01 has none: load it when a page needs it (NFR-10).
  preload: false,
  display: "swap",
  fallback: ["cursive"],
});
