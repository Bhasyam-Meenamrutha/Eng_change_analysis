import { render, screen } from "@testing-library/react";
import { MemoryRouter, Route, Routes } from "react-router-dom";
import { beforeEach, describe, expect, it, vi } from "vitest";
import ProtectedRoute from "../src/components/ProtectedRoute";
import { AuthProvider, useAuth } from "../src/context/AuthContext";
import * as authApi from "../src/services/authApi";

vi.mock("../src/services/authApi");

function FallbackStub() {
  const { user, loading } = useAuth();
  if (loading) return <div>loading</div>;
  return <div>{user ? user.landing_route : "redirect-login"}</div>;
}

describe("ProtectedRoute", () => {
  beforeEach(() => {
    vi.clearAllMocks();
    authApi.fetchHealth.mockResolvedValue({
      status: "ok",
      app_env: "dev",
      auth_provider: "env_dev",
      dev_role_hints: [],
    });
  });

  it("redirects unauthenticated users to /login", async () => {
    authApi.fetchCurrentUser.mockRejectedValue(new Error("401"));
    render(
      <AuthProvider>
        <MemoryRouter initialEntries={["/design-engineer/dashboard"]}>
          <Routes>
            <Route path="/login" element={<div>Login View</div>} />
            <Route
              path="/design-engineer/dashboard"
              element={
                <ProtectedRoute allowedRoles={["design_engineer"]}>
                  <div>DE Home</div>
                </ProtectedRoute>
              }
            />
          </Routes>
        </MemoryRouter>
      </AuthProvider>
    );

    expect(await screen.findByText("Login View")).toBeInTheDocument();
  });

  it("redirects wrong role to /unauthorized", async () => {
    authApi.fetchCurrentUser.mockResolvedValue({
      user: {
        username: "design_engineer",
        role: "design_engineer",
        landing_route: "/design-engineer/dashboard",
      },
      app_env: "dev",
    });

    render(
      <AuthProvider>
        <MemoryRouter initialEntries={["/ccb/dashboard"]}>
          <Routes>
            <Route path="/unauthorized" element={<div>Unauthorized View</div>} />
            <Route
              path="/ccb/dashboard"
              element={
                <ProtectedRoute allowedRoles={["chief_engineer"]}>
                  <div>CCB Home</div>
                </ProtectedRoute>
              }
            />
          </Routes>
        </MemoryRouter>
      </AuthProvider>
    );

    expect(await screen.findByText("Unauthorized View")).toBeInTheDocument();
  });

  it("routes unknown paths back to user landing dashboard", async () => {
    authApi.fetchCurrentUser.mockResolvedValue({
      user: {
        username: "chief_engineer",
        role: "chief_engineer",
        landing_route: "/ccb/dashboard",
      },
      app_env: "dev",
    });

    render(
      <AuthProvider>
        <MemoryRouter initialEntries={["/does-not-exist"]}>
          <Routes>
            <Route path="*" element={<FallbackStub />} />
          </Routes>
        </MemoryRouter>
      </AuthProvider>
    );

    expect(await screen.findByText("/ccb/dashboard")).toBeInTheDocument();
  });
});
