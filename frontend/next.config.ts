import type { NextConfig } from "next";

const nextConfig: NextConfig = {
  reactStrictMode: true,
  devIndicators: false,
  ...(process.env.VERCEL && !process.env.NEXT_PUBLIC_API_URL
    ? { env: { NEXT_PUBLIC_API_URL: "/" } }
    : {}),
  async redirects() {
    return [{ source: "/demo/:path*", destination: "/login", permanent: false }];
  },
};

export default nextConfig;
