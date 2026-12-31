import type { NextConfig } from "next";

const nextConfig: NextConfig = {
  reactStrictMode: true,
  devIndicators: false,
  async redirects() {
    return [{ source: "/demo/:path*", destination: "/login", permanent: false }];
  },
};

export default nextConfig;
