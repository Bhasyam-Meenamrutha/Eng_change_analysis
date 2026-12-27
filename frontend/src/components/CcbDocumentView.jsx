import {
  Alert,
  Anchor,
  Card,
  Col,
  Collapse,
  Descriptions,
  Empty,
  Row,
  Statistic,
  Table,
  Tag,
  Timeline,
} from "antd";
import {
  CheckCircleOutlined,
  ExclamationCircleOutlined,
  StopOutlined,
} from "@ant-design/icons";
import CarModelSlot from "./CarModelSlot";
import EcrRole2Tabs from "./EcrRole2Tabs";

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

const JUMP_ITEMS = [
  { key: "executive", href: "#ccb-section-executive", title: "1. Executive Summary" },
  { key: "cr", href: "#ccb-section-cr", title: "2. Change Request" },
  { key: "cad-bom", href: "#ccb-section-cad-bom", title: "3. CAD/BOM & 3D" },
  { key: "supplier", href: "#ccb-section-supplier", title: "4. Supplier Tier 1/2" },
  { key: "manufacturing", href: "#ccb-section-manufacturing", title: "5. Manufacturing" },
  { key: "cost-risk", href: "#ccb-section-cost-risk", title: "6. Cost & Risk" },
  { key: "timeline", href: "#ccb-section-timeline", title: "7. Audit Timeline" },
];

function DataUnavailable({ label }) {
  return (
    <Empty
      image={Empty.PRESENTED_IMAGE_SIMPLE}
      description={
        <span className="text-xs text-muted">
          Data unavailable — {label} has not been generated for this ECR yet.
        </span>
      }
    />
  );
}

function SupplierSection({ supOut }) {
  if (!supOut) return <DataUnavailable label="Supplier Tier 1/2 analysis" />;

  const cols = [
    {
      title: "Supplier",
      dataIndex: "name",
      key: "name",
      render: (val, rec) => (
        <div className="flex flex-wrap items-center gap-1.5">
          <span className="font-semibold text-primary">{val}</span>
          {rec.is_single_source && (
            <Tag color="error" className="m-0 text-[11px]">
              Single Source
            </Tag>
          )}
        </div>
      ),
    },
    {
      title: "Lead Time",
      dataIndex: "lead_time_days",
      key: "lead_time_days",
      width: 100,
      render: (v) => `${v ?? 0} days`,
    },
    {
      title: "PPAP",
      key: "ppap",
      width: 170,
      render: (_, rec) => (
        <div className="flex flex-wrap items-center gap-1">
          <Tag className="m-0">{rec.ppap_level || "N/A"}</Tag>
          <Tag
            color={String(rec.ppap_status).toUpperCase() === "APPROVED" ? "success" : "warning"}
            className="m-0"
          >
            {rec.ppap_status}
          </Tag>
        </div>
      ),
    },
    {
      title: "Notes",
      dataIndex: "ppap_timeline_note",
      key: "ppap_timeline_note",
      render: (v, rec) => (
        <span className="text-xs text-muted">
          {v} {rec.risk_notes || ""}
        </span>
      ),
    },
  ];

  return (
    <div className="flex flex-col gap-3">
      {supOut.single_source_alerts?.length > 0 && (
        <Alert
          type="error"
          showIcon
          message={`Single-Source Alerts (${supOut.single_source_alerts.length})`}
          description={
            <ul className="list-disc pl-5 mb-0 text-xs">
              {supOut.single_source_alerts.map((a, idx) => (
                <li key={idx}>
                  <strong>{a.supplier_name}</strong> (Tier {a.tier}, {a.lead_time_days}d):{" "}
                  {a.mitigation_note}
                </li>
              ))}
            </ul>
          }
        />
      )}
      <div className="text-sm text-primary">{supOut.summary}</div>
      <div className="text-xs font-semibold text-primary">
        Tier 1 Suppliers ({supOut.tier1_suppliers?.length || 0})
      </div>
      <Table
        rowKey={(r, i) => `t1-${r.name}-${i}`}
        columns={cols}
        dataSource={supOut.tier1_suppliers || []}
        size="small"
        pagination={false}
        className="custom-table-style"
        scroll={{ x: true }}
      />
      <div className="text-xs font-semibold text-primary mt-2">
        Tier 2 Suppliers ({supOut.tier2_suppliers?.length || 0})
      </div>
      <Table
        rowKey={(r, i) => `t2-${r.name}-${i}`}
        columns={cols}
        dataSource={supOut.tier2_suppliers || []}
        size="small"
        pagination={false}
        className="custom-table-style"
        scroll={{ x: true }}
      />
      {supOut.data_gaps?.length > 0 && (
        <Tag color="warning" className="w-fit m-0">
          Data gaps: {supOut.data_gaps.join("; ")}
        </Tag>
      )}
    </div>
  );
}

function ManufacturingSection({ mfgOut }) {
  if (!mfgOut) return <DataUnavailable label="Manufacturing impact analysis" />;

  return (
    <div className="flex flex-col gap-3">
      <div className="text-sm text-primary">{mfgOut.summary}</div>
      <Descriptions bordered size="small" column={{ xs: 1, md: 2 }}>
        <Descriptions.Item label="Production Lines">
          {(mfgOut.production_lines || []).length > 0
            ? mfgOut.production_lines.map((l) => (
                <Tag key={l} className="m-0.5">
                  {l}
                </Tag>
              ))
            : "None reported"}
        </Descriptions.Item>
        <Descriptions.Item label="Changeover / Cycle Impact">
          {mfgOut.estimated_line_changeover_hours != null
            ? `${mfgOut.estimated_line_changeover_hours} hrs · `
            : ""}
          {mfgOut.cycle_time_impact || "—"}
        </Descriptions.Item>
        <Descriptions.Item label="Tooling Changes">
          <ul className="list-disc pl-5 mb-0 text-xs">
            {(mfgOut.tooling_changes || []).map((t, i) => (
              <li key={i}>{t}</li>
            ))}
          </ul>
        </Descriptions.Item>
        <Descriptions.Item label="Fixture Changes">
          <ul className="list-disc pl-5 mb-0 text-xs">
            {(mfgOut.fixture_changes || []).map((f, i) => (
              <li key={i}>{f}</li>
            ))}
          </ul>
        </Descriptions.Item>
        <Descriptions.Item label="Validation Requirements" span={2}>
          <ul className="list-disc pl-5 mb-0 text-xs">
            {(mfgOut.validation_requirements || []).map((v, i) => (
              <li key={i}>{v}</li>
            ))}
          </ul>
        </Descriptions.Item>
      </Descriptions>
      {mfgOut.data_gaps?.length > 0 && (
        <Tag color="warning" className="w-fit m-0">
          Data gaps: {mfgOut.data_gaps.join("; ")}
        </Tag>
      )}
    </div>
  );
}

export default function CcbDocumentView({ pkg }) {
  const ecr = pkg?.ecr || {};
  const sections = pkg?.sections || {};
  const exec = sections.executive_summary || {};
  const crOut = sections.change_request || null;
  const cadSection = sections.cad_bom || {};
  const cadOut = cadSection.agent_output || null;
  const supOut = sections.supplier || null;
  const mfgOut = sections.manufacturing || null;
  const costOut = sections.cost_risk || null;
  const auditEvents = sections.audit_timeline || [];

  const cadMetrics = cadOut?.cad_metrics || {};
  const hasRole2Outputs = Boolean(
    ecr.latest_supplier_run || ecr.latest_manufacturing_run || ecr.latest_cost_risk_run
  );

  const affectedCols = [
    { title: "Part Number", dataIndex: "part_number", key: "part_number", width: 130 },
    { title: "Part Name", dataIndex: "part_name", key: "part_name" },
    { title: "Level", dataIndex: "level", key: "level", width: 65 },
    { title: "Material", dataIndex: "material", key: "material" },
    { title: "Tier 1", dataIndex: "tier1_supplier", key: "tier1_supplier" },
    { title: "Reason", dataIndex: "impact_reason", key: "impact_reason" },
  ];

  const costCols = [
    {
      title: "Category",
      dataIndex: "category",
      key: "category",
      render: (v) => <Tag className="m-0 uppercase text-[11px]">{v}</Tag>,
    },
    { title: "Description", dataIndex: "description", key: "description" },
    {
      title: "Amount (USD)",
      dataIndex: "amount_usd",
      key: "amount_usd",
      width: 130,
      render: (v) => `$${Number(v || 0).toLocaleString()}`,
    },
    { title: "Basis", dataIndex: "basis", key: "basis" },
  ];

  return (
    <div className="flex flex-col gap-4">
      <Card className="border border-border rounded-lg sticky top-2 z-10 bg-white/95 backdrop-blur">
        <Anchor direction="horizontal" affix={false} items={JUMP_ITEMS} />
      </Card>

      {/* 1. Executive Summary */}
      <Card
        id="ccb-section-executive"
        title={<span className="font-semibold text-primary">1. Executive Summary</span>}
        className="border border-border rounded-lg"
      >
        <Row gutter={[16, 16]} className="mb-3">
          <Col xs={12} md={6}>
            <Statistic
              title="Risk Score"
              value={exec.role2_risk_score ?? exec.preliminary_risk_score ?? "—"}
              suffix={
                (exec.role2_risk_score ?? exec.preliminary_risk_score) != null ? "/ 100" : ""
              }
            />
          </Col>
          <Col xs={12} md={6}>
            <Statistic
              title="One-Time Cost"
              value={
                exec.total_one_time_cost_usd != null
                  ? Number(exec.total_one_time_cost_usd)
                  : "—"
              }
              prefix={exec.total_one_time_cost_usd != null ? "$" : ""}
            />
          </Col>
          <Col xs={12} md={6}>
            <div className="text-xs text-muted mb-1">Recommendation</div>
            {exec.role2_recommendation ? (
              <Tag
                color={exec.role2_recommendation === "HOLD" ? "error" : "success"}
                icon={
                  exec.role2_recommendation === "HOLD" ? (
                    <StopOutlined />
                  ) : (
                    <CheckCircleOutlined />
                  )
                }
                className="text-sm font-bold px-3 py-1 m-0"
              >
                {exec.role2_recommendation}
              </Tag>
            ) : (
              <Tag className="m-0">Pending Role 2</Tag>
            )}
          </Col>
          <Col xs={12} md={6}>
            <div className="text-xs text-muted mb-1">Current Status</div>
            <Tag color={STATUS_COLORS[exec.status] || "default"} className="text-sm px-2 py-0.5 m-0">
              {exec.status}
            </Tag>
          </Col>
        </Row>

        <Descriptions bordered size="small" column={{ xs: 1, md: 3 }}>
          <Descriptions.Item label="ECR Number">{exec.ecr_number}</Descriptions.Item>
          <Descriptions.Item label="Target Part">
            {exec.part_name || exec.requested_part_name || exec.part_id || "—"}
          </Descriptions.Item>
          <Descriptions.Item label="Scope Status">
            <Tag color={exec.scope_status === "OUT_OF_SCOPE" ? "error" : "blue"} className="m-0">
              {exec.scope_status}
            </Tag>
          </Descriptions.Item>
          <Descriptions.Item label="Revision">v{exec.revision ?? 1}</Descriptions.Item>
          <Descriptions.Item label="Assigned Role">{exec.assigned_role}</Descriptions.Item>
          <Descriptions.Item label="Created By">{ecr.created_by || "—"}</Descriptions.Item>
          <Descriptions.Item label="Description" span={3}>
            {exec.description || "—"}
          </Descriptions.Item>
        </Descriptions>
      </Card>

      {/* 2. Change Request */}
      <Card
        id="ccb-section-cr"
        title={<span className="font-semibold text-primary">2. Change Request Analysis</span>}
        className="border border-border rounded-lg"
      >
        {!crOut ? (
          <DataUnavailable label="Change Request Agent output" />
        ) : (
          <div className="flex flex-col gap-3">
            <div className="flex flex-wrap gap-2">
              <Tag color={crOut.scope_status === "OUT_OF_SCOPE" ? "error" : "success"} className="m-0">
                {crOut.scope_status}
              </Tag>
              <Tag className="m-0">{crOut.change_type}</Tag>
            </div>
            <div className="text-sm text-primary">{crOut.summary}</div>
            {crOut.missing_information_flags?.length > 0 && (
              <Alert
                type="warning"
                showIcon
                icon={<ExclamationCircleOutlined />}
                message="Missing Information Flags"
                description={
                  <ul className="list-disc pl-5 mb-0 text-xs">
                    {crOut.missing_information_flags.map((m, i) => (
                      <li key={i}>{m}</li>
                    ))}
                  </ul>
                }
              />
            )}
            {crOut.recommended_ecr_updates?.length > 0 && (
              <Collapse
                size="small"
                items={[
                  {
                    key: "updates",
                    label: `Recommended ECR Updates (${crOut.recommended_ecr_updates.length})`,
                    children: (
                      <ul className="list-disc pl-5 mb-0 text-xs">
                        {crOut.recommended_ecr_updates.map((u, i) => (
                          <li key={i}>
                            <Tag className="m-0 mr-1 text-[10px]">{u.priority}</Tag>
                            <strong>{u.field}:</strong> {u.action} ({u.rationale})
                          </li>
                        ))}
                      </ul>
                    ),
                  },
                ]}
              />
            )}
          </div>
        )}
      </Card>

      {/* 3. CAD/BOM & 3D Evidence */}
      <Card
        id="ccb-section-cad-bom"
        title={<span className="font-semibold text-primary">3. CAD/BOM &amp; 3D Evidence (Read-Only)</span>}
        className="border border-border rounded-lg"
      >
        <div className="flex flex-col gap-4">
          <CarModelSlot
            mode="readonly"
            partId={ecr.part_id || "PART-FSP-003"}
            analysisId={cadSection.active_analysis_id || cadMetrics.analysis_id || null}
          />
          {!cadOut ? (
            <DataUnavailable label="CAD/BOM Agent output" />
          ) : (
            <>
              <Row gutter={[12, 12]}>
                <Col xs={12} md={6}>
                  <Statistic
                    title="Clash Volume"
                    value={cadMetrics.clash_volume_mm3 ?? 0}
                    suffix="mm³"
                  />
                </Col>
                <Col xs={12} md={6}>
                  <Statistic
                    title="Min Distance"
                    value={cadMetrics.min_distance_mm ?? "—"}
                    suffix={cadMetrics.min_distance_mm != null ? "mm" : ""}
                  />
                </Col>
                <Col xs={12} md={6}>
                  <Statistic
                    title="Required Clearance"
                    value={cadMetrics.required_clearance_mm ?? "—"}
                    suffix={cadMetrics.required_clearance_mm != null ? "mm" : ""}
                  />
                </Col>
                <Col xs={12} md={6}>
                  <div className="text-xs text-muted mb-1">Geometry Status</div>
                  <Tag
                    color={cadMetrics.severity_status === "CRITICAL" ? "error" : "success"}
                    className="m-0"
                  >
                    {cadMetrics.severity_status || "UNAVAILABLE"}
                  </Tag>
                </Col>
              </Row>
              <div className="text-sm text-primary">{cadOut.synthesis}</div>
              <Table
                rowKey={(r, i) => `${r.part_number}-${i}`}
                columns={affectedCols}
                dataSource={cadOut.affected_parts || []}
                size="small"
                pagination={false}
                className="custom-table-style"
                scroll={{ x: true }}
              />
            </>
          )}
          {cadSection.fix_decisions?.length > 0 && (
            <div className="pt-2 border-t border-border">
              <div className="text-xs font-semibold text-primary mb-2">
                Recorded Human-in-the-Loop Fix Decisions ({cadSection.fix_decisions.length})
              </div>
              <div className="flex flex-col gap-1.5">
                {cadSection.fix_decisions.map((fd) => (
                  <div key={fd.id} className="text-xs flex flex-wrap items-center gap-2">
                    <Tag color={fd.decision === "ACCEPT" ? "success" : "default"} className="m-0">
                      {fd.decision}
                    </Tag>
                    <span className="font-semibold text-primary">{fd.suggestion_id}</span>
                    <span className="text-muted">by {fd.actor_username} (v{fd.revision})</span>
                    {fd.comment && <span className="text-primary">— {fd.comment}</span>}
                  </div>
                ))}
              </div>
            </div>
          )}
        </div>
      </Card>

      {/* 4. Supplier Tier 1/2 */}
      <Card
        id="ccb-section-supplier"
        title={<span className="font-semibold text-primary">4. Supplier Impact (Tier 1 &amp; Tier 2)</span>}
        className="border border-border rounded-lg"
      >
        <SupplierSection supOut={supOut} />
      </Card>

      {/* 5. Manufacturing */}
      <Card
        id="ccb-section-manufacturing"
        title={<span className="font-semibold text-primary">5. Manufacturing Impact</span>}
        className="border border-border rounded-lg"
      >
        <ManufacturingSection mfgOut={mfgOut} />
      </Card>

      {/* 6. Cost & Risk */}
      <Card
        id="ccb-section-cost-risk"
        title={<span className="font-semibold text-primary">6. Cost &amp; Risk Recommendation</span>}
        className="border border-border rounded-lg"
      >
        {!costOut ? (
          <DataUnavailable label="Cost & Risk Agent output" />
        ) : (
          <div className="flex flex-col gap-3">
            <div className="flex flex-wrap items-center gap-2">
              <Tag
                color={costOut.recommendation === "HOLD" ? "error" : "success"}
                className="m-0 text-sm font-bold px-3 py-0.5"
              >
                {costOut.recommendation}
              </Tag>
              <Tag className="m-0">
                Risk Score: {costOut.risk_score}/100 ({costOut.risk_level})
              </Tag>
              <Tag className="m-0">
                Total One-Time: ${Number(costOut.total_one_time_cost_usd || 0).toLocaleString()}
              </Tag>
              {costOut.forced_hold && (
                <Tag color="error" className="m-0">
                  Forced HOLD
                </Tag>
              )}
            </div>
            <div className="text-sm text-primary">{costOut.summary}</div>
            {costOut.forced_hold_reasons?.length > 0 && (
              <Alert
                type="error"
                showIcon
                message="Deterministic Forced-HOLD Triggers"
                description={
                  <ul className="list-disc pl-5 mb-0 text-xs">
                    {costOut.forced_hold_reasons.map((r, i) => (
                      <li key={i}>{r}</li>
                    ))}
                  </ul>
                }
              />
            )}
            <Table
              rowKey={(r, i) => `${r.category}-${i}`}
              columns={costCols}
              dataSource={costOut.one_time_cost_lines || []}
              size="small"
              pagination={false}
              className="custom-table-style"
              scroll={{ x: true }}
            />
          </div>
        )}
      </Card>

      {/* Role 2 Tabbed Cross-Check (compact reuse if present) */}
      {hasRole2Outputs && (
        <Collapse
          items={[
            {
              key: "role2-tabs",
              label: "Inspect Detailed Role 2 Breakdown Tabs",
              children: (
                <EcrRole2Tabs
                  supplierRun={ecr.latest_supplier_run}
                  manufacturingRun={ecr.latest_manufacturing_run}
                  costRiskRun={ecr.latest_cost_risk_run}
                />
              ),
            },
          ]}
        />
      )}

      {/* 7. Audit Timeline */}
      <Card
        id="ccb-section-timeline"
        title={
          <span className="font-semibold text-primary">
            7. Decision &amp; Revision Audit Timeline
          </span>
        }
        className="border border-border rounded-lg"
      >
        {auditEvents.length === 0 ? (
          <DataUnavailable label="Audit timeline events" />
        ) : (
          <Timeline
            items={auditEvents.map((ev, idx) => ({
              key: `${ev.kind}-${idx}`,
              color:
                ev.kind === "CCB_DECISION"
                  ? ev.label.includes("APPROVE")
                    ? "green"
                    : ev.label.includes("REJECT") || ev.label.includes("SEND_BACK")
                      ? "red"
                      : "orange"
                  : ev.kind === "REVISION"
                    ? "blue"
                    : "gray",
              children: (
                <div className="text-xs">
                  <div className="flex flex-wrap items-center gap-1.5">
                    <strong className="text-primary">{ev.label}</strong>
                    <Tag className="m-0 text-[10px]">v{ev.revision ?? 1}</Tag>
                    <span className="text-muted">
                      {ev.actor} ({ev.role}) ·{" "}
                      {ev.timestamp ? new Date(ev.timestamp).toLocaleString() : "—"}
                    </span>
                    {ev.override_acknowledged && (
                      <Tag color="error" className="m-0 text-[10px]">
                        OVERRIDE
                      </Tag>
                    )}
                    {ev.target_role && (
                      <Tag color="warning" className="m-0 text-[10px]">
                        → {ev.target_role}
                      </Tag>
                    )}
                  </div>
                  {ev.detail && <div className="mt-1 text-sm text-primary">{ev.detail}</div>}
                </div>
              ),
            }))}
          />
        )}
      </Card>
    </div>
  );
}
