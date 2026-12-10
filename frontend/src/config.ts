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

// The guided demo shows each role in its own embedded copy of the app. The parent page names the
// iframe "mediq-embed-<role>", and window.name survives reloads and in-app navigation. An embedded
// copy keeps its own token and hides the navigation bar, so several roles can be signed in on one page.
export type EmbedRole = "patient" | "doctor" | "admin";

function detectEmbedRole(): EmbedRole | null {
  const match = /^mediq-embed-(patient|doctor|admin)$/.exec(window.name);
  return match ? (match[1] as EmbedRole) : null;
}

export const EMBED_ROLE: EmbedRole | null = detectEmbedRole();

export function embedTokenKey(role: EmbedRole): string {
  return `mediqueue_token_${role}`;
}

// Which demo account an embedded pane signs in as (only the patient pane can be switched).
export function embedAccountKey(role: EmbedRole): string {
  return `mediq_embed_account_${role}`;
}

export const TOKEN_KEY: string = EMBED_ROLE ? embedTokenKey(EMBED_ROLE) : "mediqueue_token";