// Single source of truth for the backend address.
// Production build: relative "/api" (nginx proxies it to the backend).
// Development: frontend/.env.development sets VITE_API_BASE_URL.
export const API_BASE_URL: string = import.meta.env.VITE_API_BASE_URL ?? "/api";

// Builds a WebSocket URL from the same setting. A relative base resolves against
// the page's own origin, and http maps to ws while https maps to wss.
export function buildWsUrl(path: string, params: Record<string, string> = {}): string {
  const url = new URL(API_BASE_URL, window.location.origin);
  url.protocol = url.protocol === "https:" ? "wss:" : "ws:";
  url.pathname = url.pathname.replace(/\/$/, "") + path;
  for (const [key, value] of Object.entries(params)) {
    url.searchParams.set(key, value);
  }
  return url.toString();
}

// Public link back to the main portfolio site.
export const PORTFOLIO_URL = "https://prathmeshmathur.com";