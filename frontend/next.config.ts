import type { NextConfig } from "next";

const nextConfig: NextConfig = {
  output: "standalone",
  // lets <ViewTransition> animate page navigations
  experimental: { viewTransition: true },
};

export default nextConfig;
