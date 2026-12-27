import { useState } from "react";
import { Button, Layout, Tag } from "antd";
import {
  CheckSquareOutlined,
  DashboardOutlined,
  DeploymentUnitOutlined,
  FileSearchOutlined,
  LogoutOutlined,
  MenuFoldOutlined,
  MenuUnfoldOutlined,
} from "@ant-design/icons";
import { useLocation, useNavigate } from "react-router-dom";
import { useAuth } from "../context/AuthContext";
import { ROLE_META } from "../constants/domain";
import ChatAssistantSlot from "../components/ChatAssistantSlot";

const { Sider, Header, Content } = Layout;

export default function AppShell({ children }) {
  const [collapsed, setCollapsed] = useState(false);
  const { user, appEnv, logout } = useAuth();
  const navigate = useNavigate();
  const location = useLocation();

  const meta = ROLE_META[user?.role] || {
    label: user?.role_label || "",
    shortLabel: user?.role || "",
    landingRoute: "/",
  };

  const navIcon =
    user?.role === "design_engineer" ? (
      <DashboardOutlined />
    ) : user?.role === "engineering_manager" ? (
      <FileSearchOutlined />
    ) : (
      <CheckSquareOutlined />
    );

  const handleLogout = async () => {
    await logout();
    navigate("/login", { replace: true });
  };

  const isDashboardActive = location.pathname === meta.landingRoute;

  return (
    <Layout className="min-h-screen w-full bg-background2">
      <Sider
        collapsible
        trigger={null}
        collapsed={collapsed}
        width={240}
        collapsedWidth={72}
        className="sidebar-transition bg-primary"
        style={{ background: "#0F2942" }}
      >
        <div className="h-16 px-4 flex items-center gap-2 border-b border-white/10">
          <div className="w-8 h-8 rounded-md bg-secondary flex items-center justify-center text-white font-bold text-sm shrink-0">
            EC
          </div>
          {!collapsed && (
            <div className="text-white leading-tight overflow-hidden">
              <div className="text-xs font-bold tracking-wide montserrat-font truncate">
                CHANGE ANALYZER
              </div>
              <div className="text-[10px] text-white/70 truncate">Ford Forge POC</div>
            </div>
          )}
        </div>

        <nav className="p-3 flex flex-col gap-1" aria-label="Workspace navigation">
          <button
            type="button"
            onClick={() => navigate(meta.landingRoute)}
            className={`w-full flex items-center gap-3 px-3 py-2.5 rounded-lg text-sm font-medium border-0 cursor-pointer text-left transition-colors ${
              isDashboardActive
                ? "bg-secondary text-white"
                : "bg-transparent text-white/80 hover:bg-white/10 hover:text-white"
            }`}
          >
            <span className="text-base flex items-center">{navIcon}</span>
            {!collapsed && <span className="truncate">{meta.shortLabel} Home</span>}
          </button>
          <button
            type="button"
            onClick={() => navigate("/cad-viewer")}
            className={`w-full flex items-center gap-3 px-3 py-2.5 rounded-lg text-sm font-medium border-0 cursor-pointer text-left transition-colors ${
              location.pathname === "/cad-viewer"
                ? "bg-secondary text-white"
                : "bg-transparent text-white/80 hover:bg-white/10 hover:text-white"
            }`}
          >
            <span className="text-base flex items-center">
              <DeploymentUnitOutlined />
            </span>
            {!collapsed && <span className="truncate">3D CAD Viewer</span>}
          </button>
        </nav>
      </Sider>

      <Layout className="min-w-0 bg-background2">
        <Header className="h-16 px-4 md:px-6 bg-white border-b border-border flex items-center justify-between gap-3 sticky top-0 z-10">
          <div className="flex items-center gap-3 min-w-0">
            <Button
              type="text"
              aria-label={collapsed ? "Expand sidebar" : "Collapse sidebar"}
              icon={collapsed ? <MenuUnfoldOutlined /> : <MenuFoldOutlined />}
              onClick={() => setCollapsed((c) => !c)}
            />
            <div className="min-w-0">
              <div className="text-sm font-bold text-primary montserrat-font truncate">
                Agentic Engineering Change Impact Analyzer
              </div>
            </div>
            <Tag className="hidden sm:inline-flex m-0 py-0.5 px-2 text-xs font-medium text-primary border-border bg-background2">
              {appEnv}
            </Tag>
          </div>

          <div className="flex items-center gap-2 md:gap-3 shrink-0">
            <ChatAssistantSlot roleLabel={meta.label} />
            <div className="hidden md:flex flex-col items-end leading-tight">
              <span className="text-xs font-semibold text-primary">{user?.username}</span>
              <span className="text-[11px] text-muted">{meta.shortLabel}</span>
            </div>
            <Button
              icon={<LogoutOutlined />}
              onClick={handleLogout}
              className="custom-height"
            >
              <span className="hidden sm:inline">Sign Out</span>
            </Button>
          </div>
        </Header>

        <Content className="p-4 md:p-6 min-w-0">{children}</Content>
      </Layout>
    </Layout>
  );
}
