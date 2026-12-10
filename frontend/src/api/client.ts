import axios from "axios";
import { API_BASE_URL, EMBED_ROLE, TOKEN_KEY } from "@/config";

export const apiClient = axios.create({
  baseURL: API_BASE_URL,
});

apiClient.interceptors.request.use((config) => {
  const token = localStorage.getItem(TOKEN_KEY);
  if (token) {
    config.headers.Authorization = `Bearer ${token}`;
  }
  return config;
});

apiClient.interceptors.response.use(
  (response) => response,
  (error) => {
    // A failed login is also a 401. Redirecting then would reload the page and hide the message,
    // and an embedded copy that signs itself in would loop.
    const isLoginRequest = String(error.config?.url ?? "").endsWith("/auth/login");
    if (error.response?.status === 401 && !isLoginRequest) {
      localStorage.removeItem(TOKEN_KEY);
      localStorage.removeItem("mediqueue_user");
      // An embedded copy goes back to "/" so it signs itself in again. The full app goes to the login page.
      window.location.href = EMBED_ROLE ? "/" : "/login";
    }
    return Promise.reject(error);
  }
);