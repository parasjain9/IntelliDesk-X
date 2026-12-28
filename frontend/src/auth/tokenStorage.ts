/**
 * Token storage helper for IntelliDesk X Bearer JWT authentication.
 *
 * Security note / trade-off:
 * The FastAPI backend currently returns the JWT access token in the JSON
 * response body of POST /api/v1/auth/login rather than setting an HttpOnly
 * cookie. Storing the token in localStorage persists sessions across page
 * reloads, but any JavaScript executing in the origin (e.g. via XSS) could
 * read it. Keep dependencies minimal, avoid dangerouslySetInnerHTML, apply
 * a strict Content Security Policy in production, and consider migrating to
 * HttpOnly, Secure, SameSite cookies on the backend for hardened deployments.
 */

const TOKEN_KEY = "intellidesk_access_token";
const EXPIRES_AT_KEY = "intellidesk_token_expires_at";

export function saveAccessToken(token: string, expiresInSeconds?: number): void {
  try {
    window.localStorage.setItem(TOKEN_KEY, token);
    if (typeof expiresInSeconds === "number" && expiresInSeconds > 0) {
      const expiresAt = Date.now() + expiresInSeconds * 1000;
      window.localStorage.setItem(EXPIRES_AT_KEY, String(expiresAt));
    } else {
      window.localStorage.removeItem(EXPIRES_AT_KEY);
    }
  } catch {
    // Ignore storage quota/privacy-mode errors gracefully.
  }
}

export function getAccessToken(): string | null {
  try {
    const token = window.localStorage.getItem(TOKEN_KEY);
    if (!token) return null;

    const rawExpiry = window.localStorage.getItem(EXPIRES_AT_KEY);
    if (rawExpiry) {
      const expiresAt = Number(rawExpiry);
      if (Number.isFinite(expiresAt) && Date.now() >= expiresAt) {
        clearAccessToken();
        return null;
      }
    }
    return token;
  } catch {
    return null;
  }
}

export function clearAccessToken(): void {
  try {
    window.localStorage.removeItem(TOKEN_KEY);
    window.localStorage.removeItem(EXPIRES_AT_KEY);
  } catch {
    // Ignore storage access errors gracefully.
  }
}
