import { useEffect, useRef, useState } from "react";
import { Alert, Button, Form, Input, Tag, notification } from "antd";
import {
  ExclamationCircleOutlined,
  LockOutlined,
  SafetyCertificateOutlined,
  UserOutlined,
} from "@ant-design/icons";
import { useNavigate } from "react-router-dom";
import { useAuth } from "../context/AuthContext";
import { IN_SCOPE_PARTS, WORKFLOW_STAGES } from "../constants/domain";
import TypingIndicator from "../components/TypingIndicator";

export default function LoginPage() {
  const [form] = Form.useForm();
  const [submitting, setSubmitting] = useState(false);
  const [activeStage, setActiveStage] = useState(0);
  const [errorText, setErrorText] = useState("");
  const passwordInputRef = useRef(null);
  const submittingRef = useRef(false);
  const navigate = useNavigate();
  const { user, appEnv, devRoleHints, login, sessionNotice, clearSessionNotice } = useAuth();
  const [api, contextHolder] = notification.useNotification();

  useEffect(() => {
    if (user?.landing_route) {
      navigate(user.landing_route, { replace: true });
    }
  }, [user, navigate]);

  const handleRoleHintClick = (username) => {
    form.setFieldsValue({ username });
    setErrorText("");
    setTimeout(() => {
      passwordInputRef.current?.focus();
    }, 0);
  };

  const handleFinish = async (values) => {
    if (submittingRef.current) return;
    submittingRef.current = true;
    setSubmitting(true);
    setErrorText("");
    clearSessionNotice();

    try {
      const signedInUser = await login(values.username.trim(), values.password);
      api.success({
        message: "Signed in",
        description: `Welcome, ${signedInUser.username} (${signedInUser.role_label})`,
        className: "customNotificationIcon",
      });
      navigate(signedInUser.landing_route, { replace: true });
    } catch (err) {
      const msg = err.message || "Invalid username or password.";
      setErrorText(msg);
      api.error({
        message: "Sign-in failed",
        description: msg,
        icon: <ExclamationCircleOutlined />,
        className: "errorcustomNotificationIcon",
      });
      passwordInputRef.current?.focus();
    } finally {
      submittingRef.current = false;
      setSubmitting(false);
    }
  };

  return (
    <div className="min-h-screen w-full bg-white flex flex-col lg:flex-row overflow-x-hidden">
      {contextHolder}

      {/* Left Interactive Engineering Context Panel */}
      <section className="lg:w-1/2 w-full bg-primary text-white p-8 lg:p-12 flex flex-col justify-between relative">
        <div>
          <div className="flex items-center justify-between gap-3 mb-10">
            <div className="flex items-center gap-3">
              <div className="w-10 h-10 rounded-lg bg-secondary flex items-center justify-center font-bold text-white montserrat-font">
                EC
              </div>
              <div>
                <div className="text-sm font-bold tracking-wider montserrat-font">
                  CHANGE ANALYZER
                </div>
                <div className="text-xs text-white/70">Ford Forge · Engineering AI</div>
              </div>
            </div>
            <Tag className="m-0 py-0.5 px-3 rounded-full border-white/25 bg-white/10 text-white text-xs font-semibold uppercase tracking-wide">
              {appEnv}
            </Tag>
          </div>

          <h2 className="text-2xl lg:text-3xl font-bold leading-snug montserrat-font mb-4 text-white">
            Agentic Engineering Change Impact Analyzer
          </h2>
          <p className="text-sm text-white/80 leading-relaxed max-w-xl mb-8">
            Evaluate downstream CAD geometry clashes, BOM dependencies, Tier 1 &amp; Tier 2
            suppliers, manufacturing tooling, and cost/risk scores before approving any
            Engineering Change Request.
          </p>

          {/* 3-Stage Hierarchy Preview using .trapezoid / .trapezoidd */}
          <div className="mb-8">
            <div className="text-xs uppercase tracking-wider text-white/60 font-semibold mb-3">
              3-Role Review Hierarchy
            </div>
            <div className="flex flex-wrap gap-3">
              {WORKFLOW_STAGES.map((stage, idx) => (
                <button
                  key={stage.key}
                  type="button"
                  onClick={() => setActiveStage(idx)}
                  className="bg-transparent border-0 p-0 text-left cursor-pointer"
                >
                  <div
                    className={`text-xs font-semibold mb-1.5 ${
                      activeStage === idx ? "text-white" : "text-white/65"
                    }`}
                  >
                    {idx + 1}. {stage.label}
                  </div>
                  <div className={activeStage === idx ? "trapezoid" : "trapezoidd"} />
                  <div className="text-[11px] text-white/60 mt-1.5">{stage.sub}</div>
                </button>
              ))}
            </div>
          </div>

          {/* 6 In-Scope Parts Badge Strip */}
          <div>
            <div className="text-xs uppercase tracking-wider text-white/60 font-semibold mb-3">
              In-Scope Vehicle Parts (6)
            </div>
            <div className="flex flex-wrap gap-2">
              {IN_SCOPE_PARTS.map((part) => (
                <span
                  key={part.part_id}
                  className="px-3 py-1.5 rounded-lg border border-white/20 bg-white/10 text-xs font-medium text-white"
                >
                  {part.part_name}
                </span>
              ))}
            </div>
          </div>
        </div>

        <div className="mt-10 pt-5 border-t border-white/10 flex items-center gap-2 text-xs text-white/60">
          <SafetyCertificateOutlined />
          <span>Protected session authentication · Username &amp; password only</span>
        </div>
      </section>

      {/* Right Sign-In Form Card */}
      <section className="lg:w-1/2 w-full bg-white flex items-center justify-center p-6 sm:p-10 lg:p-14">
        <div className="w-full max-w-md">
          <div className="mb-8">
            <h1 className="text-2xl font-bold text-primary montserrat-font mb-1">
              Sign in to your workspace
            </h1>
            <p className="text-sm text-muted mb-0">
              Enter your assigned username and password to continue.
            </p>
          </div>

          {sessionNotice && (
            <Alert
              type="info"
              showIcon
              message={sessionNotice}
              className="mb-5 infocustomNotificationIcon"
            />
          )}

          {errorText && (
            <Alert
              type="error"
              showIcon
              message={errorText}
              className="mb-5"
              role="alert"
            />
          )}

          <Form
            form={form}
            layout="vertical"
            onFinish={handleFinish}
            requiredMark={false}
            autoComplete="off"
          >
            <Form.Item
              label={<span className="text-xs font-semibold text-primary">Username</span>}
              name="username"
              rules={[{ required: true, whitespace: true, message: "Please enter your username" }]}
            >
              <Input
                size="large"
                prefix={<UserOutlined className="text-muted" />}
                placeholder="e.g. design_engineer"
                aria-label="Username"
              />
            </Form.Item>

            <Form.Item
              label={<span className="text-xs font-semibold text-primary">Password</span>}
              name="password"
              rules={[{ required: true, message: "Please enter your password" }]}
            >
              <Input.Password
                ref={passwordInputRef}
                size="large"
                prefix={<LockOutlined className="text-muted" />}
                placeholder="Enter your password"
                aria-label="Password"
              />
            </Form.Item>

            <Button
              type="primary"
              htmlType="submit"
              size="large"
              block
              loading={submitting}
              disabled={submitting}
              className="h-11 font-semibold rounded-lg mt-2"
            >
              {submitting ? "Signing in..." : "Sign In"}
            </Button>

            {submitting && (
              <div className="mt-3" aria-live="polite">
                <TypingIndicator />
              </div>
            )}
          </Form>

          {appEnv === "dev" && devRoleHints.length > 0 && (
            <div className="mt-8 pt-6 border-t border-border">
              <div className="text-xs font-semibold text-muted mb-2.5">
                Dev Mode Quick Fill (username only):
              </div>
              <div className="flex flex-wrap gap-2">
                {devRoleHints.map((hint) => (
                  <button
                    key={hint.username}
                    type="button"
                    onClick={() => handleRoleHintClick(hint.username)}
                    className="custom-tag-style cursor-pointer hover:border-secondary hover:text-secondary transition-colors"
                  >
                    <UserOutlined className="text-secondary text-xs" />
                    <span>{hint.username}</span>
                  </button>
                ))}
              </div>
            </div>
          )}
        </div>
      </section>
    </div>
  );
}
