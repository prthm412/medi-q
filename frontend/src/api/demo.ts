import { apiClient } from "./client";
import { embedAccountKey, type EmbedRole } from "@/config";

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