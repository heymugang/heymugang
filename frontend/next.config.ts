import type { NextConfig } from "next";

const nextConfig: NextConfig = {
  // Keep mount effects (e.g. POST /visit) firing once in dev so visit counts stay accurate.
  reactStrictMode: false,
};

export default nextConfig;
