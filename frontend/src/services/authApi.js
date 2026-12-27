import { apiRequest } from "./apiClient";

export function fetchHealth() {
  return apiRequest("/health", { method: "GET" });
}

export function loginRequest({ username, password }) {
  return apiRequest("/auth/login", {
    method: "POST",
    body: JSON.stringify({ username, password }),
  });
}

export function logoutRequest() {
  return apiRequest("/auth/logout", { method: "POST" });
}

export function fetchCurrentUser() {
  return apiRequest("/auth/me", { method: "GET" });
}
