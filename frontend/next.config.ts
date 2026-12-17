import type { NextConfig } from "next";

const config: NextConfig = process.env.NODE_ENV === "development"
  ? { async rewrites() {
        const backend = process.env.BACKEND_URL || "http://127.0.0.1:8000";
        return [{ source: "/api/:path*", destination: backend + "/api/:path*" }];
      } }
  : { output: "export", outputFileTracingRoot: process.cwd() };

export default config;
