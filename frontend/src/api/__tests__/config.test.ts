import { describe, expect, it } from "vitest";

import { buildProductionCsp, resolveApiBaseUrl } from "@/api/config";

describe("Frontend API URL & CSP Security Configuration", () => {
  it("allows localhost default and HTTP in development", () => {
    expect(resolveApiBaseUrl(undefined, false)).toBe("http://localhost:8000");
    expect(resolveApiBaseUrl("", false)).toBe("http://localhost:8000");
    expect(resolveApiBaseUrl("http://127.0.0.1:8000/", false)).toBe(
      "http://127.0.0.1:8000",
    );
    expect(resolveApiBaseUrl("https://api.dev.example/", false)).toBe(
      "https://api.dev.example",
    );
  });

  it("fails closed when API URL is missing or invalid in production", () => {
    expect(() => resolveApiBaseUrl(undefined, true)).toThrow(/VITE_API_BASE_URL/);
    expect(() => resolveApiBaseUrl("   ", true)).toThrow(/VITE_API_BASE_URL/);
    expect(() => resolveApiBaseUrl("not-a-url", true)).toThrow(/valid absolute URL/);
    expect(() => resolveApiBaseUrl("ftp://api.intellidesk.example", true)).toThrow(
      /http:\/\/ or https:\/\//,
    );
  });

  it("rejects HTTP and loopback URLs in production", () => {
    expect(() =>
      resolveApiBaseUrl("http://api.intellidesk.example", true),
    ).toThrow(/HTTPS/);
    expect(() => resolveApiBaseUrl("https://localhost:8000", true)).toThrow(
      /localhost/,
    );
    expect(() => resolveApiBaseUrl("https://127.0.0.1:8000", true)).toThrow(
      /localhost/,
    );
  });

  it("accepts valid HTTPS API URL and normalizes trailing slashes in production", () => {
    expect(resolveApiBaseUrl("https://api.intellidesk.example///", true)).toBe(
      "https://api.intellidesk.example",
    );
  });

  it("builds strict production CSP scoped to the exact HTTPS API origin", () => {
    const csp = buildProductionCsp("https://api.intellidesk.example/v1");
    const directives = csp.split("; ").map((d) => d.trim());

    expect(directives).toContain("default-src 'self'");
    expect(directives).toContain("script-src 'self'");
    expect(directives).toContain("style-src 'self'");
    expect(directives).toContain("img-src 'self' data: https:");
    expect(directives).toContain("font-src 'self' data:");
    expect(directives).toContain("connect-src 'self' https://api.intellidesk.example");
    expect(directives).toContain("object-src 'none'");
    expect(directives).toContain("base-uri 'self'");
    expect(directives).toContain("form-action 'self'");

    // Ensure unsafe directives and wildcards are absent from scripts/styles/connect.
    expect(csp).not.toContain("'unsafe-eval'");
    expect(csp).not.toContain("'unsafe-inline'");
    expect(csp).not.toMatch(/script-src[^;]*\*/);
    expect(csp).not.toMatch(/connect-src[^;]*\*/);
    expect(csp).not.toContain("http://");
    // Meta CSP cannot enforce frame-ancestors (must be sent as an HTTP header).
    expect(csp).not.toContain("frame-ancestors");
  });

  it("rejects insecure API URLs when building production CSP", () => {
    expect(() => buildProductionCsp("http://api.intellidesk.example")).toThrow(
      /HTTPS/,
    );
    expect(() => buildProductionCsp("https://localhost:8000")).toThrow(
      /localhost/,
    );
  });
});
