import { apiClient } from "./client";
import { API_BASE_URL, EMBED_ROLE, embedAccountKey, type EmbedRole } from "@/config";

export const DEMO_PASSWORD = "seed_password_123";

// Public demo logins. patient2 has a visit today, so check-in can be tried straight away.
export const DEMO_ACCOUNTS = [
  { role: "patient", label: "Patient", name: "Rohan Gupta", email: "patient2@mediq.dev" },
  { role: "doctor", label: "Doctor", name: "Dr. Anjali Sharma", email: "dr.sharma@mediq.dev" },
  { role: "admin", label: "Admin", name: "Demo administrator", email: "admin@mediq.dev" },
] as const;

export async function getDemoStatus(): Promise<boolean> {
  const response = await apiClient.get<{ enabled: boolean }>("/demo/status", { timeout: 8000 });
  return response.data.enabled;
}

export async function resetDemoData(): Promise<void> {
  await apiClient.post("/demo/reset");
  // An embedded admin view tells the demo page, so the other panes reload with the fresh data.
  if (EMBED_ROLE) window.parent.postMessage({ type: "mediq-demo-reset" }, window.location.origin);
}

// Resets the data only when the new day has no visits yet. Safe to call on every page load.
export async function ensureDemoFresh(): Promise<boolean> {
  const response = await apiClient.post<{ reset: boolean }>("/demo/ensure-fresh", null, { timeout: 30000 });
  return response.data.reset;
}

// Signs in as the public demo admin and resets. It uses plain fetch on purpose: that leaves the
// login the app stored for itself alone, and the app's 401 handling does not get involved.
export async function restartDemo(): Promise<void> {
  const admin = DEMO_ACCOUNTS.find((a) => a.role === "admin");
  if (!admin) throw new Error("No demo admin account");

  const login = await fetch(`${API_BASE_URL}/auth/login`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ email: admin.email, password: DEMO_PASSWORD }),
  });
  if (!login.ok) throw new Error("Demo admin login failed");
  const { access_token } = (await login.json()) as { access_token: string };

  const reset = await fetch(`${API_BASE_URL}/demo/reset`, {
    method: "POST",
    headers: { Authorization: `Bearer ${access_token}` },
  });
  if (!reset.ok) throw new Error("Demo reset failed");
}

export const PATIENT_CHOICES = [
  { email: "patient2@mediq.dev", name: "Rohan Gupta" },
  { email: "patient3@mediq.dev", name: "Meera Nair" },
  { email: "patient4@mediq.dev", name: "Vikram Singh" },
] as const;

// The demo account an embedded pane signs in as.
export function demoEmailFor(role: EmbedRole): string {
  const fallback = DEMO_ACCOUNTS.find((a) => a.role === role)?.email ?? "";
  if (role !== "patient") return fallback;
  let saved: string | null = null;
  try {
    saved = localStorage.getItem(embedAccountKey(role));
  } catch {
    // storage can be blocked, use the default
  }
  return PATIENT_CHOICES.find((c) => c.email === saved)?.email ?? fallback;
}