import { routes, type VercelConfig } from "@vercel/config/v1";

// Route all requests through the browser's own origin so host-only cookies work.
const origin = process.env.RENDER_API_ORIGIN?.trim().replace(/\/$/, "");
if (!origin || !/^https:\/\/[a-z0-9][a-z0-9-]*\.onrender\.com$/.test(origin)) {
  throw new Error(
    "Set RENDER_API_ORIGIN to the HTTPS origin of your Render web service, without /api.",
  );
}

export const config: VercelConfig = {
  framework: "vite",
  buildCommand: "npm run build",
  outputDirectory: "dist",
  rewrites: [routes.rewrite("/api/(.*)", origin + "/api/$1")],
};
