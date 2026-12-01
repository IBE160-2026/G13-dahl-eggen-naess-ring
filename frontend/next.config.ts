import type { NextConfig } from "next";

// Story 1.2 adds the CSP and the rest of the shell (AD-17 to AD-20).
const nextConfig: NextConfig = {
  output: "standalone",
  poweredByHeader: false,
};

export default nextConfig;
