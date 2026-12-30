const DEV_DEFAULT_API_BASE_URL = "http://localhost:8000";
const LOOPBACK_HOSTS = new Set(["localhost", "127.0.0.1", "0.0.0.0", "::1", "[::1]"]);

function isLoopbackHostname(hostname: string): boolean {
  const normalized = hostname.trim().toLowerCase();
  return LOOPBACK_HOSTS.has(normalized) || normalized.endsWith(".localhost");
}

/**
 * Validates and normalizes the backend API base URL.
 *
 * - Development: defaults to http://localhost:8000 when unset; allows http/https.
 * - Production: requires an explicit, valid HTTPS URL targeting a non-loopback host.
 */
export function resolveApiBaseUrl(
  rawBaseUrl: string | undefined,
  isProduction: boolean,
): string {
  const trimmed = (rawBaseUrl ?? "").trim();

  if (!trimmed) {
    if (isProduction) {
      throw new Error(
        "VITE_API_BASE_URL must be explicitly configured with an HTTPS URL in production.",
      );
    }
    return DEV_DEFAULT_API_BASE_URL;
  }

  let parsed: URL;
  try {
    parsed = new URL(trimmed);
  } catch {
    throw new Error("VITE_API_BASE_URL must be a valid absolute URL.");
  }

  if (parsed.protocol !== "http:" && parsed.protocol !== "https:") {
    throw new Error("VITE_API_BASE_URL must use http:// or https://.");
  }

  if (isProduction) {
    if (parsed.protocol !== "https:") {
      throw new Error("VITE_API_BASE_URL must use HTTPS in production.");
    }
    if (!parsed.hostname || isLoopbackHostname(parsed.hostname)) {
      throw new Error(
        "VITE_API_BASE_URL must not target localhost or loopback hosts in production.",
      );
    }
  }

  return trimmed.replace(/\/+$/, "");
}

/**
 * Builds the strict Content Security Policy string injected into production builds.
 *
 * Important hosting/CDN requirement:
 * Directives that browsers ignore inside `<meta http-equiv="Content-Security-Policy">`
 * or that require HTTP response headers MUST be configured at the hosting/CDN layer:
 *   - Content-Security-Policy: ...; frame-ancestors 'none'
 *   - Strict-Transport-Security: max-age=31536000; includeSubDomains
 *   - X-Content-Type-Options: nosniff
 *   - X-Frame-Options: DENY
 *
 * `style-src` omits `'unsafe-inline'` because the application uses compiled external
 * CSS (Tailwind v4) with no inline `style` attributes in `src/`.
 */
export function buildProductionCsp(apiBaseUrl: string): string {
  const validated = resolveApiBaseUrl(apiBaseUrl, true);
  const apiOrigin = new URL(validated).origin;
  return [
    "default-src 'self'",
    "script-src 'self'",
    "style-src 'self'",
    "img-src 'self' data: https:",
    "font-src 'self' data:",
    `connect-src 'self' ${apiOrigin}`,
    "object-src 'none'",
    "base-uri 'self'",
    "form-action 'self'",
  ].join("; ");
}
