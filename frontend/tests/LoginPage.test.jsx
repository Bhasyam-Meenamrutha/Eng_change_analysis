import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter, Route, Routes } from "react-router-dom";
import { beforeEach, describe, expect, it, vi } from "vitest";
import LoginPage from "../src/pages/LoginPage";
import { AuthProvider } from "../src/context/AuthContext";
import * as authApi from "../src/services/authApi";

vi.mock("../src/services/authApi");

function renderLogin() {
  return render(
    <AuthProvider>
      <MemoryRouter initialEntries={["/login"]}>
        <Routes>
          <Route path="/login" element={<LoginPage />} />
          <Route path="/design-engineer/dashboard" element={<div>DE Dashboard</div>} />
        </Routes>
      </MemoryRouter>
    </AuthProvider>
  );
}

describe("LoginPage", () => {
  beforeEach(() => {
    vi.clearAllMocks();
    authApi.fetchCurrentUser.mockRejectedValue(new Error("Unauthorized"));
  });

  it("shows dev role-hint chips that fill username only and focus password", async () => {
    authApi.fetchHealth.mockResolvedValue({
      status: "ok",
      app_env: "dev",
      auth_provider: "env_dev",
      dev_role_hints: [{ username: "design_engineer", role_label: "Design Engineer" }],
    });

    renderLogin();
    const chip = await screen.findByRole("button", { name: /design_engineer/i });
    await userEvent.click(chip);

    const usernameInput = screen.getByLabelText("Username");
    const passwordInput = screen.getByLabelText("Password");
    expect(usernameInput).toHaveValue("design_engineer");
    expect(passwordInput).toHaveValue("");
    await waitFor(() => expect(passwordInput).toHaveFocus());
  });

  it("hides dev role-hint chips in development mode", async () => {
    authApi.fetchHealth.mockResolvedValue({
      status: "ok",
      app_env: "development",
      auth_provider: "secret_manager",
      dev_role_hints: [],
    });

    renderLogin();
    await screen.findByText(/sign in to your workspace/i);
    expect(screen.queryByText(/quick fill/i)).not.toBeInTheDocument();
  });

  it("prevents duplicate login submissions while request is in flight and redirects on success", async () => {
    let resolveLogin;
    authApi.fetchHealth.mockResolvedValue({
      status: "ok",
      app_env: "dev",
      auth_provider: "env_dev",
      dev_role_hints: [],
    });
    authApi.loginRequest.mockImplementation(
      () =>
        new Promise((resolve) => {
          resolveLogin = resolve;
        })
    );

    renderLogin();
    fireEvent.change(await screen.findByLabelText("Username"), {
      target: { value: "design_engineer" },
    });
    fireEvent.change(screen.getByLabelText("Password"), {
      target: { value: "secret" },
    });

    const submitBtn = screen.getByRole("button", { name: /sign in/i });
    fireEvent.click(submitBtn);
    fireEvent.click(submitBtn);

    await waitFor(() => expect(authApi.loginRequest).toHaveBeenCalledTimes(1));

    resolveLogin({
      user: {
        username: "design_engineer",
        role: "design_engineer",
        role_label: "Design Engineer (Creator)",
        landing_route: "/design-engineer/dashboard",
      },
      app_env: "dev",
    });

    expect(await screen.findByText("DE Dashboard")).toBeInTheDocument();
  });

  it("shows generic error feedback on invalid credentials", async () => {
    authApi.fetchHealth.mockResolvedValue({
      status: "ok",
      app_env: "dev",
      auth_provider: "env_dev",
      dev_role_hints: [],
    });
    authApi.loginRequest.mockRejectedValue(new Error("Invalid username or password."));

    renderLogin();
    fireEvent.change(await screen.findByLabelText("Username"), {
      target: { value: "design_engineer" },
    });
    fireEvent.change(screen.getByLabelText("Password"), {
      target: { value: "badpass" },
    });
    fireEvent.click(screen.getByRole("button", { name: /sign in/i }));

    expect(await screen.findByRole("alert")).toHaveTextContent(
      "Invalid username or password."
    );
  });
});
