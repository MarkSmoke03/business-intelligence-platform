import type { NextConfig } from "next";

/**
 * The browser never talks to FastAPI directly: requests to /api/backend/* are rewritten
 * to the API server. This keeps one origin (no CORS in the browser) and keeps the API URL
 * out of client bundles. Server components call the API directly via API_URL.
 */
const apiUrl = process.env.API_URL ?? "http://localhost:8000";

const nextConfig: NextConfig = {
  reactStrictMode: true,
  poweredByHeader: false,
  async rewrites() {
    return [{ source: "/api/backend/:path*", destination: `${apiUrl}/api/:path*` }];
  },
};

export default nextConfig;
