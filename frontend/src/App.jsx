import { ConfigProvider } from "antd";
import { BrowserRouter, Navigate, Route, Routes } from "react-router-dom";
import { AuthProvider, useAuth } from "./context/AuthContext";
import ProtectedRoute from "./components/ProtectedRoute";
import HomeLoader from "./components/HomeLoader";
import LoginPage from "./pages/LoginPage";
import DesignEngineerDashboard from "./pages/DesignEngineerDashboard";
import EngineeringManagerDashboard from "./pages/EngineeringManagerDashboard";
import ChiefEngineerDashboard from "./pages/ChiefEngineerDashboard";
import CadViewerPage from "./pages/CadViewerPage";
import Role1EcrDetailPage from "./pages/Role1EcrDetailPage";
import Role2EcrDetailPage from "./pages/Role2EcrDetailPage";
import EcrDetailPlaceholderPage from "./pages/EcrDetailPlaceholderPage";
import UnauthorizedPage from "./pages/UnauthorizedPage";

function FallbackRedirect() {
  const { user, loading } = useAuth();
  if (loading) return <HomeLoader message="Loading workspace..." />;
  return <Navigate to={user ? user.landing_route : "/login"} replace />;
}

export default function App() {
  return (
    <ConfigProvider
      theme={{
        token: {
          colorPrimary: "#0F2942",
          colorInfo: "#1677FF",
          fontFamily: "Montserrat, sans-serif",
          borderRadius: 6,
        },
      }}
    >
      <AuthProvider>
        <BrowserRouter>
          <Routes>
            <Route path="/login" element={<LoginPage />} />
            <Route path="/unauthorized" element={<UnauthorizedPage />} />

            <Route
              path="/design-engineer/dashboard"
              element={
                <ProtectedRoute allowedRoles={["design_engineer"]}>
                  <DesignEngineerDashboard />
                </ProtectedRoute>
              }
            />
            <Route
              path="/design-engineer/ecrs/:id"
              element={
                <ProtectedRoute allowedRoles={["design_engineer"]}>
                  <Role1EcrDetailPage />
                </ProtectedRoute>
              }
            />

            <Route
              path="/manager/dashboard"
              element={
                <ProtectedRoute allowedRoles={["engineering_manager"]}>
                  <EngineeringManagerDashboard />
                </ProtectedRoute>
              }
            />
            <Route
              path="/manager/ecrs/:id"
              element={
                <ProtectedRoute allowedRoles={["engineering_manager"]}>
                  <Role2EcrDetailPage />
                </ProtectedRoute>
              }
            />

            <Route
              path="/ccb/dashboard"
              element={
                <ProtectedRoute allowedRoles={["chief_engineer"]}>
                  <ChiefEngineerDashboard />
                </ProtectedRoute>
              }
            />
            <Route
              path="/ccb/ecrs/:id"
              element={
                <ProtectedRoute allowedRoles={["chief_engineer"]}>
                  <EcrDetailPlaceholderPage />
                </ProtectedRoute>
              }
            />

            <Route
              path="/cad-viewer"
              element={
                <ProtectedRoute
                  allowedRoles={[
                    "design_engineer",
                    "engineering_manager",
                    "chief_engineer",
                  ]}
                >
                  <CadViewerPage />
                </ProtectedRoute>
              }
            />

            <Route path="*" element={<FallbackRedirect />} />
          </Routes>
        </BrowserRouter>
      </AuthProvider>
    </ConfigProvider>
  );
}
