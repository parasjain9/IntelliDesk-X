import tailwindcss from "@tailwindcss/vite";
import react from "@vitejs/plugin-react";
import { defineConfig, loadEnv, type Plugin, type PluginOption } from "vite";

import { buildProductionCsp, resolveApiBaseUrl } from "./src/api/config.ts";

// Minimal ambient typing to avoid adding @types/node solely for vite.config.ts.
declare const process: {
  cwd(): string;
  env: Record<string, string | undefined>;
};

/**
 * Injects the production `<meta http-equiv="Content-Security-Policy">` and referrer
 * policy into `dist/index.html`.
 *
 * Note: `frame-ancestors 'none'`, `Strict-Transport-Security`,
 * `X-Content-Type-Options: nosniff`, and `X-Frame-Options: DENY` MUST be set as
 * HTTP response headers at the hosting/CDN layer (they are ignored in `<meta>` tags).
 */
function productionSecurityHeadersPlugin(apiBaseUrl: string): Plugin {
  const csp = buildProductionCsp(apiBaseUrl);

  return {
    name: "intellidesk-production-csp",
    apply: "build",
    transformIndexHtml() {
      return [
        {
          tag: "meta",
          attrs: {
            "http-equiv": "Content-Security-Policy",
            content: csp,
          },
          injectTo: "head-prepend",
        },
        {
          tag: "meta",
          attrs: {
            name: "referrer",
            content: "strict-origin-when-cross-origin",
          },
          injectTo: "head-prepend",
        },
      ];
    },
  };
}

export default defineConfig(({ command, mode }) => {
  const env = loadEnv(mode, process.cwd(), "VITE_");
  const isProdBuild = command === "build" && mode === "production";
  const plugins: PluginOption[] = [react(), tailwindcss()];

  if (isProdBuild) {
    const validatedApiUrl = resolveApiBaseUrl(
      process.env.VITE_API_BASE_URL ?? env.VITE_API_BASE_URL,
      true,
    );
    plugins.push(productionSecurityHeadersPlugin(validatedApiUrl));
  }

  return {
    plugins,
    resolve: {
      alias: {
        "@": decodeURIComponent(new URL("./src", import.meta.url).pathname),
      },
    },
    build: {
      rollupOptions: {
        output: {
          manualChunks(id) {
            if (!id.includes("node_modules")) return undefined;
            if (
              id.includes("/react/") ||
              id.includes("/react-dom/") ||
              id.includes("/react-router")
            ) {
              return "vendor-react";
            }
            if (id.includes("/axios/")) {
              return "vendor-http";
            }
            if (id.includes("/lucide-react/")) {
              return "vendor-icons";
            }
            return undefined;
          },
        },
      },
    },
    server: {
      port: 5173,
      strictPort: false,
    },
  };
});
