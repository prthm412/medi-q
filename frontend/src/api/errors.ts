import { isAxiosError } from "axios";

export function authErrorMessage(error: unknown, action: "login" | "signup"): string {
  if (!isAxiosError(error)) return "Something went wrong. Please try again.";
  if (!error.response) return "Cannot reach the server. Check your connection and try again.";

  const status = error.response.status;
  if (status === 401 && action === "login") return "Invalid email or password";
  if (status === 409 && action === "signup") return "That email is already registered";
  if (status === 422) return "That email address is not valid";
  if (status >= 500) return "The server had a problem. Please try again shortly.";
  return action === "login" ? "Login failed. Please try again." : "Signup failed. Please try again.";
}