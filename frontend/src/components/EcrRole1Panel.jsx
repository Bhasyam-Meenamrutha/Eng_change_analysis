import { useState } from "react";
import {
  Alert,
  Button,
  Card,
  Descriptions,
  Form,
  Input,
  InputNumber,
  Modal,
  Progress,
  Table,
  Tabs,
  Tag,
  Timeline,
  Upload,
  notification,
} from "antd";
import {
  CheckCircleOutlined,
  ExclamationCircleOutlined,
  PlayCircleOutlined,
  SendOutlined,
  UploadOutlined,
} from "@ant-design/icons";
import CarModelSlot from "./CarModelSlot";
import {
  runRole1Analysis,
  saveFixDecision,
  submitEcrToManager,
  uploadEcrRevision,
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

const RISK_COLORS = {
  LOW: "success",
  MEDIUM: "warning",
  HIGH: "volcano",
  CRITICAL: "error",
};

const PRIORITY_COLORS = {
  HIGH: "error",
  MEDIUM: "warning",
  LOW: "default",
};

const EDITABLE_STATUSES = new Set([
  "DRAFT",
  "ROLE1_READY",
  "RETURNED_TO_DESIGN_ENGINEER",
]);

export default function EcrRole1Panel({ ecr, onUpdated }) {
  const [running, setRunning] = useState(false);
  const [submitting, setSubmitting] = useState(false);
  const [revisionModalOpen, setRevisionModalOpen] = useState(false);
  const [submitModalOpen, setSubmitModalOpen] = useState(false);
  const [modifyModalData, setModifyModalData] = useState(null);
  const [selectedFile, setSelectedFile] = useState(null);
  const [revisionSummary, setRevisionSummary] = useState("");
  const [submitComment, setSubmitComment] = useState("");
  const [uploadingRev, setUploadingRev] = useState(false);
  const [savingFix, setSavingFix] = useState(false);
  const [modifyForm] = Form.useForm();
  const [api, contextHolder] = notification.useNotification();

  const isEditable = EDITABLE_STATUSES.has(ecr.status);
  const canSubmit = ecr.status === "ROLE1_READY";
  const crOutput = ecr.latest_change_request_run?.output_json || null;
  const cadOutput = ecr.latest_cad_bom_run?.output_json || null;
  const breakdown = ecr.preliminary_risk_breakdown || cadOutput?.risk_breakdown || null;

  const handleRunRole1 = async () => {
    setRunning(true);
    try {
      const res = await runRole1Analysis(ecr.id);
      onUpdated?.(res.ecr);
      api.success({
        message: "Role 1 analysis complete",
        description: `Preliminary risk score: ${res.ecr.preliminary_risk_score ?? "—"}/100 (${res.ecr.readiness_indicator ?? "—"})`,
        className: "successcustomNotificationIcon",
      });
    } catch (err) {
      api.error({
        message: "Role 1 analysis failed",
        description: err.message,
        className: "errorcustomNotificationIcon",
      });
    } finally {
      setRunning(false);
    }
  };

  const handleUploadRevision = async () => {
    if (!selectedFile) {
      api.warning({ message: "Select a revised ECR file first." });
      return;
    }
    setUploadingRev(true);
    try {
      const updated = await uploadEcrRevision(ecr.id, {
        file: selectedFile,
        summary: revisionSummary,
      });
      onUpdated?.(updated);
      setRevisionModalOpen(false);
      setSelectedFile(null);
      setRevisionSummary("");
      api.success({
        message: `Uploaded revision v${updated.revision}`,
        description: "Prior revisions remain preserved for audit. Re-run Role 1 to recalculate risk.",
        className: "successcustomNotificationIcon",
      });
    } catch (err) {
      api.error({
        message: "Revision upload failed",
        description: err.message,
        className: "errorcustomNotificationIcon",
      });
    } finally {
      setUploadingRev(false);
    }
  };

  const handleSubmitToManager = async () => {
    setSubmitting(true);
    try {
      const updated = await submitEcrToManager(ecr.id, submitComment);
      onUpdated?.(updated);
      setSubmitModalOpen(false);
      setSubmitComment("");
      api.success({
        message: "Submitted to Engineering Manager",
        description: `${updated.ecr_number} transitioned to SUBMITTED_TO_MANAGER.`,
        className: "successcustomNotificationIcon",
      });
    } catch (err) {
      api.error({
        message: "Submit failed",
        description: err.message,
        className: "errorcustomNotificationIcon",
      });
    } finally {
      setSubmitting(false);
    }
  };

  const handleCadFixDecision = async (evt) => {
    if (!isEditable) {
      api.warning({
        message: "ECR is locked",
        description: "Return ECR to Design Engineer before recording fix decisions.",
      });
      return;
    }
    if (!evt?.analysis_id || !evt?.suggestion_id) return;

    if (evt.decision === "modify_requested") {
      const initialVals = {};
      Object.entries(evt.parameter_changes || {}).forEach(([k, v]) => {
        initialVals[k] = Number(v.after ?? v.before ?? 0);
      });
      modifyForm.setFieldsValue({ parameters: initialVals, comment: "" });
      setModifyModalData(evt);
      return;
    }

    const mappedDecision = evt.decision === "accepted" ? "ACCEPT" : "REJECT";
    setSavingFix(true);
    try {
      const updated = await saveFixDecision(ecr.id, {
        analysis_id: evt.analysis_id,
        suggestion_id: evt.suggestion_id,
        decision: mappedDecision,
        comment:
          mappedDecision === "ACCEPT"
            ? "Accepted via embedded 3D CAD viewer (HITL)."
            : "Rejected via embedded 3D CAD viewer (HITL).",
      });
      onUpdated?.(updated);
      api.success({
        message: `Fix suggestion ${mappedDecision}`,
        description: `${evt.suggestion_id} saved to audit log.`,
        className: "successcustomNotificationIcon",
      });
    } catch (err) {
      api.error({
        message: "Failed to save fix decision",
        description: err.message,
        className: "errorcustomNotificationIcon",
      });
    } finally {
      setSavingFix(false);
    }
  };

  const handleConfirmModifyFix = async () => {
    try {
      const values = await modifyForm.validateFields();
      setSavingFix(true);
      const updated = await saveFixDecision(ecr.id, {
        analysis_id: modifyModalData.analysis_id,
        suggestion_id: modifyModalData.suggestion_id,
        decision: "MODIFY",
        modified_parameters: values.parameters,
        comment: values.comment || "Modified parameters via HITL dialog.",
      });
      onUpdated?.(updated);
      setModifyModalData(null);
      api.success({
        message: "Modified fix applied & re-verified",
        description: "Re-run Role 1 Analysis to update the preliminary risk score.",
        className: "successcustomNotificationIcon",
      });
    } catch (err) {
      if (err?.message) {
        api.error({
          message: "Modify fix failed",
          description: err.message,
          className: "errorcustomNotificationIcon",
        });
      }
    } finally {
      setSavingFix(false);
    }
  };

  const bomColumns = [
    { title: "Part #", dataIndex: "part_number", key: "part_number", width: 130 },
    { title: "Name", dataIndex: "part_name", key: "part_name" },
    { title: "Material", dataIndex: "material", key: "material", width: 120 },
    {
      title: "Variants",
      dataIndex: "vehicle_variants",
      key: "vehicle_variants",
      render: (vars) => (vars || []).map((v) => <Tag key={v} className="m-0.5">{v}</Tag>),
    },
    { title: "Tier 1", dataIndex: "tier1_supplier", key: "tier1_supplier" },
    { title: "Tier 2", dataIndex: "tier2_supplier", key: "tier2_supplier" },
    { title: "Impact", dataIndex: "impact_reason", key: "impact_reason" },
  ];

  return (
    <div className="flex flex-col gap-5">
      {contextHolder}

      {ecr.last_return_comment && ecr.status === "RETURNED_TO_DESIGN_ENGINEER" && (
        <Alert
          type="error"
          showIcon
          icon={<ExclamationCircleOutlined />}
          message={`Returned by ${ecr.last_return_comment.actor_username} (${ecr.last_return_comment.actor_role})`}
          description={ecr.last_return_comment.comment || "Please revise this ECR and re-run Role 1."}
        />
      )}

      {/* Header Metadata & Actions */}
      <Card
        className="border border-border rounded-lg"
        title={
          <div className="flex flex-wrap items-center gap-2">
            <span className="font-bold text-primary">
              {ecr.ecr_number} — {ecr.title}
            </span>
            <Tag color={STATUS_COLORS[ecr.status] || "default"} className="m-0">
              {ecr.status}
            </Tag>
            <Tag className="m-0">v{ecr.revision}</Tag>
            <Tag color={ecr.scope_status === "OUT_OF_SCOPE" ? "error" : "blue"} className="m-0">
              {ecr.scope_status}
            </Tag>
          </div>
        }
        extra={
          <div className="flex flex-wrap gap-2">
            <Button
              icon={<UploadOutlined />}
              disabled={!isEditable}
              onClick={() => setRevisionModalOpen(true)}
            >
              Re-upload Revised ECR
            </Button>
            <Button
              type="primary"
              icon={<PlayCircleOutlined />}
              loading={running}
              disabled={!isEditable}
              onClick={handleRunRole1}
            >
              Run Role 1 Analysis
            </Button>
            <Button
              type="primary"
              icon={<SendOutlined />}
              style={canSubmit ? { background: "#1f9e6b", borderColor: "#1f9e6b" } : undefined}
              disabled={!canSubmit}
              loading={submitting}
              onClick={() => setSubmitModalOpen(true)}
            >
              Submit to Engineering Manager
            </Button>
          </div>
        }
      >
        <Descriptions bordered size="small" column={{ xs: 1, md: 3 }}>
          <Descriptions.Item label="Target Part">
            {ecr.part_name || ecr.requested_part_name || "Unspecified"}
            {ecr.part_id ? ` (${ecr.part_id})` : ""}
          </Descriptions.Item>
          <Descriptions.Item label="Active Document">
            {ecr.active_document_filename || "None uploaded yet"}
          </Descriptions.Item>
          <Descriptions.Item label="Readiness">
            {ecr.readiness_indicator ? (
              <Tag
                color={ecr.readiness_indicator === "READY_TO_SUBMIT" ? "success" : "warning"}
                icon={ecr.readiness_indicator === "READY_TO_SUBMIT" ? <CheckCircleOutlined /> : null}
              >
                {ecr.readiness_indicator}
              </Tag>
            ) : (
              <span className="text-muted">Run Role 1 to evaluate</span>
            )}
          </Descriptions.Item>
          <Descriptions.Item label="Description" span={3}>
            {ecr.description || "No description provided."}
          </Descriptions.Item>
        </Descriptions>

        {!canSubmit && isEditable && (
          <p className="text-xs text-muted mt-3 mb-0">
            Run Role 1 Analysis (Change Request Agent → CAD/BOM Agent) before submitting to the Engineering Manager.
          </p>
        )}
      </Card>

      {/* Preliminary Risk Score Breakdown */}
      {breakdown && (
        <Card
          title={<span className="font-semibold text-primary">Preliminary Technical / CAD / BOM Risk Score</span>}
          className="border border-border rounded-lg"
          extra={
            <Tag color={RISK_COLORS[breakdown.risk_level] || "default"} className="m-0 text-sm px-3 py-0.5 font-semibold">
              {breakdown.total_score}/100 · {breakdown.risk_level}
            </Tag>
          }
        >
          <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
            <div>
              <div className="flex justify-between text-xs mb-1">
                <span className="text-muted">Clash &amp; Clearance</span>
                <span className="font-semibold">{breakdown.clash_points}/55</span>
              </div>
              <Progress
                percent={Math.round((breakdown.clash_points / 55) * 100)}
                strokeColor={breakdown.clash_points >= 35 ? "#d93025" : "#1f9e6b"}
                showInfo={false}
              />
            </div>
            <div>
              <div className="flex justify-between text-xs mb-1">
                <span className="text-muted">Affected BOM Parts</span>
                <span className="font-semibold">{breakdown.bom_points}/25</span>
              </div>
              <Progress
                percent={Math.round((breakdown.bom_points / 25) * 100)}
                strokeColor="#0F2942"
                showInfo={false}
              />
            </div>
            <div>
              <div className="flex justify-between text-xs mb-1">
                <span className="text-muted">Missing Specifications</span>
                <span className="font-semibold">{breakdown.missing_spec_points}/20</span>
              </div>
              <Progress
                percent={Math.round((breakdown.missing_spec_points / 20) * 100)}
                strokeColor={breakdown.missing_spec_points > 0 ? "#fa8c16" : "#1f9e6b"}
                showInfo={false}
              />
            </div>
          </div>
          <p className="text-xs text-muted mt-3 mb-0">{breakdown.rationale}</p>
        </Card>
      )}

      {/* Tabbed Change Request & CAD/BOM Agent Reports */}
      <Card className="border border-border rounded-lg">
        <Tabs
          items={[
            {
              key: "cr",
              label: "1. Change Request Agent",
              children: crOutput ? (
                <div className="flex flex-col gap-4">
                  <Alert
                    type={crOutput.scope_status === "OUT_OF_SCOPE" ? "error" : "info"}
                    showIcon
                    message="What You Need To Do"
                    description={crOutput.design_engineer_guidance}
                  />
                  <Descriptions bordered size="small" column={{ xs: 1, md: 2 }}>
                    <Descriptions.Item label="Scope">{crOutput.scope_status}</Descriptions.Item>
                    <Descriptions.Item label="Change Type">{crOutput.change_type}</Descriptions.Item>
                    <Descriptions.Item label="Variants">
                      {crOutput.affected_variants?.length
                        ? crOutput.affected_variants.map((v) => <Tag key={v}>{v}</Tag>)
                        : "Unspecified"}
                    </Descriptions.Item>
                    <Descriptions.Item label="Compliance Triggers">
                      {crOutput.compliance_triggers?.length
                        ? crOutput.compliance_triggers.join(" · ")
                        : "None flagged"}
                    </Descriptions.Item>
                  </Descriptions>

                  {crOutput.missing_information_flags?.length > 0 && (
                    <div>
                      <div className="text-xs font-bold text-primary mb-2">
                        Missing Information Flags ({crOutput.missing_information_flags.length})
                      </div>
                      <ul className="list-disc pl-5 text-xs text-muted flex flex-col gap-1">
                        {crOutput.missing_information_flags.map((flag, idx) => (
                          <li key={idx}>{flag}</li>
                        ))}
                      </ul>
                    </div>
                  )}

                  <div>
                    <div className="text-xs font-bold text-primary mb-2">
                      Recommended ECR Updates ({crOutput.recommended_ecr_updates?.length || 0})
                    </div>
                    <div className="flex flex-col gap-2">
                      {(crOutput.recommended_ecr_updates || []).map((rec, idx) => (
                        <div
                          key={idx}
                          className="border border-border rounded-lg p-3 bg-background3 flex flex-col gap-1"
                        >
                          <div className="flex items-center gap-2 text-xs">
                            <Tag color={PRIORITY_COLORS[rec.priority] || "default"} className="m-0">
                              {rec.priority}
                            </Tag>
                            <span className="font-semibold text-primary">{rec.field}</span>
                          </div>
                          <div className="text-xs text-primary">{rec.action}</div>
                          <div className="text-[11px] text-muted">{rec.rationale}</div>
                        </div>
                      ))}
                    </div>
                  </div>
                </div>
              ) : (
                <p className="text-sm text-muted mb-0">
                  No Change Request Agent output yet. Click <strong>Run Role 1 Analysis</strong> above.
                </p>
              ),
            },
            {
              key: "cad_bom",
              label: "2. CAD / BOM Agent",
              children: cadOutput ? (
                <div className="flex flex-col gap-4">
                  <Alert
                    type={cadOutput.readiness_indicator === "READY_TO_SUBMIT" ? "success" : "warning"}
                    showIcon
                    message={cadOutput.synthesis}
                    description={cadOutput.recommended_next_step}
                  />
                  <Descriptions bordered size="small" column={{ xs: 1, md: 4 }}>
                    <Descriptions.Item label="Analysis ID">
                      <span className="font-mono text-xs">{cadOutput.cad_metrics?.analysis_id || "—"}</span>
                    </Descriptions.Item>
                    <Descriptions.Item label="Max Clash Volume">
                      <strong>{cadOutput.cad_metrics?.clash_volume_mm3 ?? 0} mm³</strong>
                    </Descriptions.Item>
                    <Descriptions.Item label="Min Distance">
                      <strong>{cadOutput.cad_metrics?.min_distance_mm ?? "—"} mm</strong>
                    </Descriptions.Item>
                    <Descriptions.Item label="CAD Status">
                      <Tag>{cadOutput.cad_metrics?.severity_status || "UNAVAILABLE"}</Tag>
                    </Descriptions.Item>
                  </Descriptions>

                  {cadOutput.data_gaps?.length > 0 && (
                    <Alert
                      type="info"
                      showIcon
                      message="Data Gaps"
                      description={cadOutput.data_gaps.join(" · ")}
                    />
                  )}

                  <div className="custom-table-style">
                    <div className="text-xs font-bold text-primary mb-2">
                      Affected BOM Items ({cadOutput.affected_parts?.length || 0})
                    </div>
                    <Table
                      rowKey="part_number"
                      columns={bomColumns}
                      dataSource={cadOutput.affected_parts || []}
                      size="small"
                      pagination={false}
                      scroll={{ x: true }}
                    />
                  </div>
                </div>
              ) : (
                <p className="text-sm text-muted mb-0">
                  No CAD/BOM Agent output yet. Click <strong>Run Role 1 Analysis</strong> above.
                </p>
              ),
            },
            {
              key: "history",
              label: `Revisions & Audit (${ecr.revision_history?.length || 0})`,
              children: (
                <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
                  <div>
                    <div className="text-xs font-bold text-primary mb-2">Revision History (Immutable)</div>
                    <Timeline
                      items={(ecr.revision_history || []).map((rev) => ({
                        children: (
                          <div className="text-xs">
                            <span className="font-semibold text-primary">v{rev.revision}</span>{" "}
                            <Tag className="m-0">{rev.source}</Tag>
                            <div>{rev.summary}</div>
                            <div className="text-muted text-[11px]">
                              {rev.filename || "no file"} · {rev.created_by}
                            </div>
                          </div>
                        ),
                      }))}
                    />
                  </div>
                  <div>
                    <div className="text-xs font-bold text-primary mb-2">Workflow Transitions</div>
                    <Timeline
                      items={(ecr.transitions || []).map((tr) => ({
                        children: (
                          <div className="text-xs">
                            <span className="font-semibold">{tr.from_status} → {tr.to_status}</span>
                            <div className="text-muted text-[11px]">
                              {tr.actor_username} ({tr.actor_role}) · v{tr.revision}
                            </div>
                            {tr.comment && <div>{tr.comment}</div>}
                          </div>
                        ),
                      }))}
                    />
                  </div>
                </div>
              ),
            },
          ]}
        />
      </Card>

      {/* Embedded Interactive Babylon.js Car Design 3D Model */}
      <CarModelSlot
        mode={isEditable ? "editable" : "readonly"}
        partId={ecr.part_id || "PART-FSP-003"}
        analysisId={ecr.active_analysis_id || null}
        onFixDecision={handleCadFixDecision}
      />

      {/* Recorded HITL Fix Decisions */}
      {ecr.fix_decisions?.length > 0 && (
        <Card
          title={<span className="font-semibold text-primary">HITL Fix Decisions Audit</span>}
          className="border border-border rounded-lg"
        >
          <div className="flex flex-col gap-2">
            {ecr.fix_decisions.map((fd) => (
              <div key={fd.id} className="border border-border rounded-lg p-2.5 text-xs flex flex-wrap justify-between gap-2">
                <div>
                  <Tag color={fd.decision === "ACCEPT" ? "success" : fd.decision === "REJECT" ? "error" : "warning"}>
                    {fd.decision}
                  </Tag>
                  <span className="font-semibold">{fd.suggestion_id}</span> · v{fd.revision}
                  {fd.comment && <span className="text-muted ml-2">{fd.comment}</span>}
                </div>
                <span className="text-muted">{fd.actor_username}</span>
              </div>
            ))}
          </div>
        </Card>
      )}

      {/* Re-upload Revised ECR Modal */}
      <Modal
        title="Re-upload Revised ECR Document"
        open={revisionModalOpen}
        onCancel={() => setRevisionModalOpen(false)}
        onOk={handleUploadRevision}
        confirmLoading={uploadingRev}
        okText="Upload Revision"
      >
        <div className="flex flex-col gap-3">
          <p className="text-xs text-muted mb-0">
            Creates immutable revision <strong>v{ecr.revision + 1}</strong>. Prior revisions remain
            archived for audit, and you can re-run Role 1 afterwards.
          </p>
          <Upload
            beforeUpload={(file) => {
              setSelectedFile(file);
              return false;
            }}
            onRemove={() => setSelectedFile(null)}
            maxCount={1}
            fileList={selectedFile ? [selectedFile] : []}
          >
            <Button icon={<UploadOutlined />}>Select Revised ECR File</Button>
          </Upload>
          <Input.TextArea
            rows={3}
            placeholder="Describe what changed in this revision (e.g., adjusted front extension from 60mm to 52mm)..."
            value={revisionSummary}
            onChange={(e) => setRevisionSummary(e.target.value)}
          />
        </div>
      </Modal>

      {/* Submit to Engineering Manager Modal */}
      <Modal
        title="Submit ECR to Engineering Manager"
        open={submitModalOpen}
        onCancel={() => setSubmitModalOpen(false)}
        onOk={handleSubmitToManager}
        confirmLoading={submitting}
        okText="Submit to Manager"
      >
        <p className="text-xs text-muted">
          Transitions <strong>{ecr.ecr_number}</strong> (v{ecr.revision}) from{" "}
          <code>ROLE1_READY</code> to <code>SUBMITTED_TO_MANAGER</code>.
        </p>
        <Input.TextArea
          rows={3}
          placeholder="Optional handoff notes for Engineering Manager..."
          value={submitComment}
          onChange={(e) => setSubmitComment(e.target.value)}
        />
      </Modal>

      {/* Modify HITL Fix Modal */}
      <Modal
        title={`Modify Fix Suggestion: ${modifyModalData?.suggestion_id || ""}`}
        open={Boolean(modifyModalData)}
        onCancel={() => setModifyModalData(null)}
        onOk={handleConfirmModifyFix}
        confirmLoading={savingFix}
        okText="Apply & Re-verify"
      >
        <Form form={modifyForm} layout="vertical">
          {Object.keys(modifyModalData?.parameter_changes || {}).map((pname) => (
            <Form.Item
              key={pname}
              name={["parameters", pname]}
              label={`${pname} (mm)`}
              rules={[{ required: true, message: "Enter numeric value" }]}
            >
              <InputNumber className="w-full" />
            </Form.Item>
          ))}
          <Form.Item name="comment" label="Modification Rationale">
            <Input.TextArea rows={2} placeholder="Why are you modifying the suggested parameter?" />
          </Form.Item>
        </Form>
      </Modal>
    </div>
  );
}
