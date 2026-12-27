import { useCallback, useEffect, useState } from "react";
import {
  Alert,
  Button,
  Card,
  Descriptions,
  Input,
  Modal,
  Spin,
  Tag,
  Timeline,
  notification,
} from "antd";
import {
  ArrowLeftOutlined,
  CommentOutlined,
  PlayCircleOutlined,
  RollbackOutlined,
  SendOutlined,
} from "@ant-design/icons";
import { useNavigate, useParams } from "react-router-dom";
import AppShell from "../layouts/AppShell";
import CarModelSlot from "../components/CarModelSlot";
import EcrRole2Tabs from "../components/EcrRole2Tabs";
import ReportExportButtons from "../components/ReportExportButtons";
import {
  addManagerComment,
  getEcrDetail,
  returnEcrToDesignEngineer,
  runRole2Analysis,
  submitEcrToCcb,
} from "../services/ecrApi";

const STATUS_COLORS = {
  DRAFT: "default",
  ROLE1_RUNNING: "processing",
  ROLE1_READY: "cyan",
  SUBMITTED_TO_MANAGER: "blue",
  ROLE2_RUNNING: "processing",
  ROLE2_READY: "geekblue",
  SUBMITTED_TO_CCB: "gold",
  RETURNED_TO_DESIGN_ENGINEER: "error",
  RETURNED_TO_MANAGER: "warning",
  APPROVED: "success",
  ON_HOLD: "orange",
  REJECTED: "red",
};

const ROLE2_RUNNABLE_STATUSES = new Set([
  "SUBMITTED_TO_MANAGER",
  "RETURNED_TO_MANAGER",
  "ROLE2_READY",
]);

const ROLE2_RETURNABLE_STATUSES = new Set([
  "SUBMITTED_TO_MANAGER",
  "RETURNED_TO_MANAGER",
  "ROLE2_READY",
]);

export default function Role2EcrDetailPage() {
  const { id } = useParams();
  const navigate = useNavigate();
  const [ecr, setEcr] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [runningRole2, setRunningRole2] = useState(false);
  const [savingComment, setSavingComment] = useState(false);
  const [returning, setReturning] = useState(false);
  const [submittingCcb, setSubmittingCcb] = useState(false);
  const [commentText, setCommentText] = useState("");
  const [submitModalOpen, setSubmitModalOpen] = useState(false);
  const [submitCcbComment, setSubmitCcbComment] = useState("");
  const [api, contextHolder] = notification.useNotification();

  const loadEcr = useCallback(async () => {
    setLoading(true);
    setError("");
    try {
      const data = await getEcrDetail(id);
      setEcr(data);
    } catch (err) {
      setError(err.message || "Unable to load ECR record.");
    } finally {
      setLoading(false);
    }
  }, [id]);

  useEffect(() => {
    loadEcr();
  }, [loadEcr]);

  const canRunRole2 = ecr ? ROLE2_RUNNABLE_STATUSES.has(ecr.status) : false;
  const canReturnToDe = ecr ? ROLE2_RETURNABLE_STATUSES.has(ecr.status) : false;
  const canSubmitToCcb = ecr?.status === "ROLE2_READY";

  const crOutput = ecr?.latest_change_request_run?.output_json || null;
  const cadOutput = ecr?.latest_cad_bom_run?.output_json || null;

  const handleRunRole2 = async () => {
    setRunningRole2(true);
    try {
      const res = await runRole2Analysis(ecr.id);
      setEcr(res.ecr);
      api.success({
        message: "Role 2 analysis complete",
        description: `Risk score: ${res.ecr.role2_risk_score ?? "—"}/100 (${res.ecr.role2_recommendation ?? "—"})`,
        className: "successcustomNotificationIcon",
      });
    } catch (err) {
      api.error({
        message: "Role 2 analysis failed",
        description: err.message,
        className: "errorcustomNotificationIcon",
      });
    } finally {
      setRunningRole2(false);
    }
  };

  const handleAddComment = async () => {
    if (!commentText.trim()) {
      api.warning({ message: "Enter a non-empty review comment before saving." });
      return;
    }
    setSavingComment(true);
    try {
      const updated = await addManagerComment(ecr.id, commentText);
      setEcr(updated);
      setCommentText("");
      api.success({
        message: "Manager comment saved",
        className: "successcustomNotificationIcon",
      });
    } catch (err) {
      api.error({
        message: "Could not save comment",
        description: err.message,
        className: "errorcustomNotificationIcon",
      });
    } finally {
      setSavingComment(false);
    }
  };

  const handleReturnToDesignEngineer = async () => {
    if (!commentText.trim()) {
      api.warning({
        message: "Comment required",
        description: "Provide a clear reason in the Manager Comment Box before sending back to Design Engineer.",
      });
      return;
    }
    setReturning(true);
    try {
      const updated = await returnEcrToDesignEngineer(ecr.id, commentText);
      setEcr(updated);
      setCommentText("");
      api.success({
        message: "Returned to Design Engineer",
        description: `${updated.ecr_number} assigned back to Design Engineer with your comment.`,
        className: "successcustomNotificationIcon",
      });
    } catch (err) {
      api.error({
        message: "Send back failed",
        description: err.message,
        className: "errorcustomNotificationIcon",
      });
    } finally {
      setReturning(false);
    }
  };

  const handleSubmitToCcb = async () => {
    setSubmittingCcb(true);
    try {
      const updated = await submitEcrToCcb(ecr.id, submitCcbComment);
      setEcr(updated);
      setSubmitModalOpen(false);
      setSubmitCcbComment("");
      api.success({
        message: "Submitted to Chief Engineer / CCB",
        description: `${updated.ecr_number} transitioned to SUBMITTED_TO_CCB.`,
        className: "successcustomNotificationIcon",
      });
    } catch (err) {
      api.error({
        message: "Submit to CCB failed",
        description: err.message,
        className: "errorcustomNotificationIcon",
      });
    } finally {
      setSubmittingCcb(false);
    }
  };

  return (
    <AppShell>
      {contextHolder}
      <div className="flex flex-col gap-5 max-w-[1440px] mx-auto">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <Button
            icon={<ArrowLeftOutlined />}
            onClick={() => navigate("/manager/dashboard")}
          >
            Back to Manager Dashboard
          </Button>
          <div className="flex flex-wrap items-center gap-2">
            {ecr?.id && <ReportExportButtons ecrId={ecr.id} />}
            <Tag className="custom-tag-style m-0 py-1 px-3 text-xs">
              Role 2 Detail · Supplier, Manufacturing &amp; Cost/Risk (BL-008)
            </Tag>
          </div>
        </div>

        {loading ? (
          <div className="py-12 flex justify-center">
            <Spin size="large" tip="Loading Manager ECR workspace..." />
          </div>
        ) : error ? (
          <Alert type="error" showIcon message="Could not load ECR" description={error} />
        ) : (
          <div className="flex flex-col gap-5">
            {ecr.status === "RETURNED_TO_MANAGER" && ecr.last_return_comment && (
              <Alert
                type="warning"
                showIcon
                message={`Returned to Engineering Manager by ${ecr.last_return_comment.actor_username} (${ecr.last_return_comment.actor_role})`}
                description={
                  <div className="text-sm">
                    <div className="font-medium text-primary">{ecr.last_return_comment.comment}</div>
                    <div className="text-xs text-muted mt-1">
                      {new Date(ecr.last_return_comment.created_at).toLocaleString()}
                    </div>
                  </div>
                }
              />
            )}

            <Card className="border border-border rounded-lg">
              <div className="flex flex-wrap items-start justify-between gap-4">
                <div>
                  <div className="flex flex-wrap items-center gap-2 mb-1">
                    <h1 className="text-xl font-bold text-primary montserrat-font mb-0">
                      {ecr.ecr_number}: {ecr.title}
                    </h1>
                    <Tag color={STATUS_COLORS[ecr.status] || "default"} className="m-0 font-semibold">
                      {ecr.status}
                    </Tag>
                    <Tag className="m-0">Rev v{ecr.revision}</Tag>
                    {ecr.role2_recommendation && (
                      <Tag
                        color={ecr.role2_recommendation === "HOLD" ? "error" : "success"}
                        className="m-0 font-bold"
                      >
                        {ecr.role2_recommendation}
                      </Tag>
                    )}
                  </div>
                  <p className="text-sm text-muted mb-2">{ecr.description || "No description provided."}</p>
                  <div className="flex flex-wrap gap-2 text-xs text-muted">
                    <span>Assigned Role: <strong className="text-primary">{ecr.assigned_role}</strong></span>
                    <span>·</span>
                    <span>Part: <strong className="text-primary">{ecr.part_name || ecr.requested_part_name || "Unspecified"}</strong></span>
                    {ecr.part_id && <span>({ecr.part_id})</span>}
                  </div>
                </div>

                <div className="flex flex-wrap gap-2">
                  <Button
                    type="primary"
                    icon={<PlayCircleOutlined />}
                    onClick={handleRunRole2}
                    loading={runningRole2}
                    disabled={!canRunRole2}
                  >
                    {ecr.latest_cost_risk_run ? "Re-run Role 2 Agents" : "Run Role 2 Agents"}
                  </Button>
                  <Button
                    type="primary"
                    icon={<SendOutlined />}
                    disabled={!canSubmitToCcb}
                    onClick={() => setSubmitModalOpen(true)}
                  >
                    Approve &amp; Submit to Chief Engineer / CCB
                  </Button>
                </div>
              </div>

              {runningRole2 && (
                <div className="mt-4 p-3 border border-border rounded-md bg-background2 flex items-center gap-3">
                  <div className="typing-indicator" aria-label="Running Role 2 agents">
                    <span />
                    <span />
                    <span />
                  </div>
                  <span className="text-sm text-primary font-medium">
                    Running Supplier Agent, Manufacturing Agent, and Cost &amp; Risk Agent...
                  </span>
                </div>
              )}
            </Card>

            <Card
              size="small"
              title={<span className="font-semibold text-primary">Read-Only Role 1 Summary (Change Request &amp; CAD/BOM)</span>}
              className="border border-border rounded-lg"
            >
              <Descriptions size="small" column={{ xs: 1, md: 3 }} bordered>
                <Descriptions.Item label="Scope Status">
                  <Tag color={ecr.scope_status === "IN_SCOPE" ? "success" : "warning"} className="m-0">
                    {ecr.scope_status}
                  </Tag>
                </Descriptions.Item>
                <Descriptions.Item label="Preliminary Risk Score">
                  {ecr.preliminary_risk_score != null ? (
                    <span className="font-semibold text-primary">
                      {ecr.preliminary_risk_score}/100 ({ecr.preliminary_risk_level})
                    </span>
                  ) : (
                    "—"
                  )}
                </Descriptions.Item>
                <Descriptions.Item label="CAD Status / Clash">
                  {cadOutput?.cad_metrics ? (
                    <span>
                      {cadOutput.cad_metrics.severity_status} ·{" "}
                      {cadOutput.cad_metrics.clash_volume_mm3} mm³ · min{" "}
                      {cadOutput.cad_metrics.min_distance_mm ?? "—"} mm
                    </span>
                  ) : (
                    "Not run"
                  )}
                </Descriptions.Item>
                <Descriptions.Item label="Change Summary" span={3}>
                  {crOutput?.summary || "No Role 1 Change Request summary available."}
                </Descriptions.Item>
              </Descriptions>
            </Card>

            <CarModelSlot
              mode="readonly"
              partId={ecr.part_id || "PART-FSP-003"}
              analysisId={ecr.active_analysis_id}
            />

            <EcrRole2Tabs
              supplierRun={ecr.latest_supplier_run}
              manufacturingRun={ecr.latest_manufacturing_run}
              costRiskRun={ecr.latest_cost_risk_run}
            />

            <Card
              title={
                <span className="font-semibold text-primary flex items-center gap-2">
                  <CommentOutlined /> Manager Comment Box &amp; Routing Decision
                </span>
              }
              className="border border-border rounded-lg"
            >
              <div className="flex flex-col gap-3">
                <Input.TextArea
                  rows={4}
                  value={commentText}
                  onChange={(e) => setCommentText(e.target.value)}
                  placeholder="Add review notes, supplier/tooling risks, or required revisions for the Design Engineer..."
                />
                <div className="flex flex-wrap gap-2 justify-end">
                  <Button
                    icon={<CommentOutlined />}
                    onClick={handleAddComment}
                    loading={savingComment}
                  >
                    Save Comment
                  </Button>
                  <Button
                    danger
                    icon={<RollbackOutlined />}
                    onClick={handleReturnToDesignEngineer}
                    loading={returning}
                    disabled={!canReturnToDe}
                  >
                    Send Back to Design Engineer
                  </Button>
                </div>

                {ecr.manager_comments?.length > 0 && (
                  <div className="mt-3 pt-3 border-t border-border">
                    <div className="text-xs font-semibold text-primary mb-2">
                      Recorded Manager Comments ({ecr.manager_comments.length})
                    </div>
                    <Timeline
                      items={ecr.manager_comments.map((mc) => ({
                        color:
                          mc.action === "RETURNED_TO_DESIGN_ENGINEER"
                            ? "red"
                            : mc.action === "SUBMITTED_TO_CCB"
                              ? "green"
                              : "blue",
                        children: (
                          <div className="text-xs">
                            <div className="flex flex-wrap items-center gap-1.5">
                              <strong className="text-primary">{mc.actor_username}</strong>
                              <Tag className="m-0 text-[10px]">v{mc.revision}</Tag>
                              <Tag className="m-0 text-[10px]">{mc.action}</Tag>
                              <span className="text-muted">
                                {new Date(mc.created_at).toLocaleString()}
                              </span>
                            </div>
                            <div className="mt-1 text-sm text-primary">{mc.comment}</div>
                          </div>
                        ),
                      }))}
                    />
                  </div>
                )}
              </div>
            </Card>

            {ecr.ccb_comments?.length > 0 && (
              <Card
                title={
                  <span className="font-semibold text-primary flex items-center gap-2">
                    <CommentOutlined /> CCB Review Comments (Read-Only)
                  </span>
                }
                className="border border-border rounded-lg"
              >
                <div className="flex flex-col gap-2">
                  {ecr.ccb_comments.map((c) => (
                    <div key={c.id} className="p-2.5 rounded border border-border bg-background2 text-xs">
                      <div className="flex flex-wrap items-center gap-1.5 mb-1">
                        <strong className="text-primary">{c.author_username}</strong>
                        <Tag className="m-0 text-[10px]">{c.section_key}</Tag>
                        <Tag className="m-0 text-[10px]">v{c.revision}</Tag>
                        {c.is_edited && (
                          <Tag color="gold" className="m-0 text-[10px]">
                            Edited
                          </Tag>
                        )}
                      </div>
                      <div className="text-sm text-primary whitespace-pre-wrap">{c.comment}</div>
                    </div>
                  ))}
                </div>
              </Card>
            )}
          </div>
        )}
      </div>

      <Modal
        title="Approve & Submit to Chief Engineer / CCB"
        open={submitModalOpen}
        onOk={handleSubmitToCcb}
        onCancel={() => setSubmitModalOpen(false)}
        confirmLoading={submittingCcb}
        okText="Submit to CCB"
      >
        <p className="text-sm text-muted">
          Confirm sending <strong>{ecr?.ecr_number}</strong> (Rev v{ecr?.revision}) to Chief Engineer / CCB.
          {ecr?.role2_recommendation === "HOLD" && (
            <span className="block text-red-600 font-semibold mt-1">
              Note: Cost &amp; Risk currently recommends HOLD. Include rationale for CCB review.
            </span>
          )}
        </p>
        <Input.TextArea
          rows={3}
          value={submitCcbComment}
          onChange={(e) => setSubmitCcbComment(e.target.value)}
          placeholder="Optional Manager endorsement or risk summary for CCB..."
        />
      </Modal>
    </AppShell>
  );
}
