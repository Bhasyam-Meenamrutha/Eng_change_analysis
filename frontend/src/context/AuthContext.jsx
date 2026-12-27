import { createContext, useCallback, useContext, useEffect, useState } from "react";
import { fetchCurrentUser, fetchHealth, loginRequest, logoutRequest } from "../services/authApi";

const AuthContext = createContext(null);

export function AuthProvider({ children }) {
  const [user, setUser] = useState(null);
  const [appEnv, setAppEnv] = useState("dev");
  const [authProvider, setAuthProvider] = useState("env_dev");
  const [devRoleHints, setDevRoleHints] = useState([]);
  const [loading, setLoading] = useState(true);
  const [sessionNotice, setSessionNotice] = useState("");

  const bootstrap = useCallback(async () => {
    setLoading(true);
    try {
      const health = await fetchHealth();
      setAppEnv(health.app_env || "dev");
      setAuthProvider(health.auth_provider || "env_dev");
      setDevRoleHints(Array.isArray(health.dev_role_hints) ? health.dev_role_hints : []);
    } catch {
      // Keep login screen usable even if health temporarily fails
    }

    try {
      const me = await fetchCurrentUser();
      setUser(me.user);
      if (me.app_env) setAppEnv(me.app_env);
      setSessionNotice("");
    } catch {
      setUser(null);
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    bootstrap();
  }, [bootstrap]);

  const login = useCallback(async (username, password) => {
    const data = await loginRequest({ username, password });
    setUser(data.user);
    if (data.app_env) setAppEnv(data.app_env);
    setSessionNotice("");
    return data.user;
  }, []);

  const logout = useCallback(async () => {
    try {
      await logoutRequest();
    } catch {
      // Clear local auth state regardless of network failure
    }
    setUser(null);
    setSessionNotice("");
  }, []);

  const expireSession = useCallback((message = "Your session expired. Please sign in again.") => {
    setUser(null);
    setSessionNotice(message);
  }, []);

  return (
    <AuthContext.Provider
      value={{
        user,
        appEnv,
        authProvider,
        devRoleHints,
        loading,
        sessionNotice,
        clearSessionNotice: () => setSessionNotice(""),
        login,
        logout,
        expireSession,
        refresh: bootstrap,
      }}
    >
      {children}
    </AuthContext.Provider>
  );
}

export function useAuth() {
  const ctx = useContext(AuthContext);
  if (!ctx) {
    throw new Error("useAuth must be used inside AuthProvider");
  }
  return ctx;
}
