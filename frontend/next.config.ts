import type { NextConfig } from "next";
import path from "path";

const nextConfig: NextConfig = {
  outputFileTracingRoot: path.join(__dirname),
  experimental: {
    proxyTimeout: 300000,
  },
  async rewrites() {
    const rawBackend = process.env.BACKEND_URL?.trim();
    const backendUrl = rawBackend
      ? rawBackend.replace(/\/+$/, "")
      : process.env.NODE_ENV !== "production"
      ? "http://127.0.0.1:8000"
      : "";
    if (!backendUrl) {
      return [];
    }
    return [
      {
        source: "/api/:path*",
        destination: `${backendUrl}/api/:path*`,
      },
    ];
  },
};

export default nextConfig;
