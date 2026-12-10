import { apiClient } from "./client";

export const DEMO_PASSWORD = "seed_password_123";

// Public demo logins. patient2 has a visit today, so check-in can be tried straight away.
export const DEMO_ACCOUNTS = [
  { role: "patient", label: "Patient", name: "Rohan Gupta", email: "patient2@mediq.dev" },
  { role: "doctor", label: "Doctor", name: "Dr. Anjali Sharma", email: "dr.sharma@mediq.dev" },
  { role: "admin", label: "Admin", name: "Demo administrator", email: "admin@mediq.dev" },
] as const;

export async function getDemoStatus(): Promise<boolean> {
  const response = await apiClient.get<{ enabled: boolean }>("/demo/status");
  return response.data.enabled;
}

export async function resetDemoData(): Promise<void> {
  await apiClient.post("/demo/reset");
}