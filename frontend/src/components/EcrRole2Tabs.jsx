import { Alert, Card, Col, Empty, Progress, Row, Slider, Statistic, Table, Tabs, Tag } from "antd";
import {
  AlertOutlined,
  CheckCircleOutlined,
  DollarOutlined,
  StopOutlined,
  ToolOutlined,
  TruckOutlined,
} from "@ant-design/icons";

const RISK_COLORS = {
  LOW: "#52c41a",
  MEDIUM: "#faad14",
  HIGH: "#fa541c",
  CRITICAL: "#cf1322",
};

const RISK_TAG_COLORS = {
  LOW: "success",
  MEDIUM: "warning",
  HIGH: "volcano",
  CRITICAL: "error",
};

function DataGapsAndCitations({ dataGaps = [], citations = [] }) {
  return (
    <div className="flex flex-col gap-3 mt-4">
      {dataGaps.length > 0 && (
        <Alert
          type="warning"
          showIcon
          message="Data Gaps & Unverified Items"
          description={
            <ul className="list-disc pl-5 mb-0 text-xs">
              {dataGaps.map((gap, i) => (
                <li key={i}>{gap}</li>
              ))}
            </ul>
          }
        />
      )}
      {citations.length > 0 && (
        <div className="flex flex-wrap items-center gap-1.5 text-xs text-muted">
          <span className="font-semibold text-primary">Sources:</span>
          {citations.map((c, i) => (
            <Tag key={i} className="m-0 text-xs">
              {c}
            </Tag>
          ))}
        </div>
      )}
    </div>
  );
}

export default function EcrRole2Tabs({ supplierRun, manufacturingRun, costRiskRun }) {
  const supOut = supplierRun?.output_json || null;
  const mfgOut = manufacturingRun?.output_json || null;
  const costOut = costRiskRun?.output_json || null;

  const supplierColumns = [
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
      width: 105,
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
      title: "Parts Supplied",
      dataIndex: "parts_supplied",
      key: "parts_supplied",
      render: (parts) =>
        (parts || []).map((p) => (
          <Tag key={p} className="m-0.5 text-[11px]">
            {p}
          </Tag>
        )),
    },
    {
      title: "PPAP Timeline / Risk Notes",
      key: "notes",
      render: (_, rec) => (
        <div className="text-xs text-muted">
          <div>{rec.ppap_timeline_note}</div>
          {rec.risk_notes && <div className="mt-0.5">{rec.risk_notes}</div>}
        </div>
      ),
    },
  ];

  const costColumns = [
    {
      title: "Category",
      dataIndex: "category",
      key: "category",
      width: 170,
      render: (val) => (
        <Tag className="m-0 capitalize">{String(val || "").replace(/_/g, " ")}</Tag>
      ),
    },
    { title: "Description", dataIndex: "description", key: "description" },
    { title: "Basis", dataIndex: "basis", key: "basis", render: (v) => <span className="text-xs text-muted">{v}</span> },
    {
      title: "Amount (USD)",
      dataIndex: "amount_usd",
      key: "amount_usd",
      align: "right",
      width: 140,
      render: (v) => (
        <span className="font-semibold text-primary">
          ${Number(v || 0).toLocaleString("en-US", { minimumFractionDigits: 2, maximumFractionDigits: 2 })}
        </span>
      ),
    },
  ];

  const supplierTabContent = !supOut ? (
    <Empty description="Run Role 2 Agents to evaluate Tier 1 and Tier 2 suppliers." />
  ) : (
    <div className="flex flex-col gap-4">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <p className="text-sm text-primary mb-0">{supOut.summary}</p>
        <div className="flex flex-wrap gap-2">
          <div className="trapezoid" aria-hidden="true" />
          <Tag color="blue" className="m-0">
            Max Lead: {supOut.max_lead_time_days} days
          </Tag>
        </div>
      </div>

      {supOut.single_source_alerts?.length > 0 && (
        <Alert
          type="error"
          showIcon
          icon={<AlertOutlined />}
          message={`${supOut.single_source_alerts.length} Single-Source Dependency Alert(s)`}
          description={
            <ul className="list-disc pl-5 mb-0 text-xs">
              {supOut.single_source_alerts.map((a, i) => (
                <li key={i}>
                  <strong>
                    {a.supplier_name} (Tier {a.tier})
                  </strong>{" "}
                  — {a.lead_time_days}d lead, PPAP {a.ppap_status}: {a.mitigation_note}
                </li>
              ))}
            </ul>
          }
        />
      )}

      <Card
        size="small"
        title={<span className="font-semibold text-primary">Tier 1 Suppliers ({supOut.tier1_suppliers?.length || 0})</span>}
        className="border border-border rounded-lg custom-table-style"
      >
        <Table
          rowKey="name"
          columns={supplierColumns}
          dataSource={supOut.tier1_suppliers || []}
          size="small"
          pagination={false}
          rowClassName="compact-row"
          scroll={{ x: true }}
          locale={{ emptyText: "No Tier 1 suppliers matched." }}
        />
      </Card>

      <Card
        size="small"
        title={<span className="font-semibold text-primary">Tier 2 Suppliers ({supOut.tier2_suppliers?.length || 0})</span>}
        className="border border-border rounded-lg custom-table-style"
      >
        <Table
          rowKey="name"
          columns={supplierColumns}
          dataSource={supOut.tier2_suppliers || []}
          size="small"
          pagination={false}
          rowClassName="compact-row"
          scroll={{ x: true }}
          locale={{ emptyText: "No Tier 2 suppliers matched." }}
        />
      </Card>

      <div className="text-xs text-muted bg-background2 border border-border rounded-md p-3">
        <strong className="text-primary">PPAP Summary:</strong> {supOut.ppap_summary}
      </div>

      <DataGapsAndCitations dataGaps={supOut.data_gaps} citations={supOut.citations} />
    </div>
  );

  const manufacturingTabContent = !mfgOut ? (
    <Empty description="Run Role 2 Agents to evaluate manufacturing, tooling, and validation impacts." />
  ) : (
    <div className="flex flex-col gap-4">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <p className="text-sm text-primary mb-0">{mfgOut.summary}</p>
        <div className="flex flex-wrap gap-2">
          <div className="trapezoidd" aria-hidden="true" />
          {mfgOut.estimated_line_changeover_hours != null && (
            <Tag color="geekblue" className="m-0">
              Changeover: {mfgOut.estimated_line_changeover_hours} hrs
            </Tag>
          )}
        </div>
      </div>

      <Row gutter={[16, 16]}>
        <Col xs={24} md={12}>
          <Card size="small" title="Affected Production Lines" className="border border-border h-full">
            {mfgOut.production_lines?.length ? (
              <ul className="list-disc pl-5 mb-0 text-sm">
                {mfgOut.production_lines.map((line, i) => (
                  <li key={i} className="mb-1">{line}</li>
                ))}
              </ul>
            ) : (
              <span className="text-xs text-muted">No production lines listed.</span>
            )}
          </Card>
        </Col>
        <Col xs={24} md={12}>
          <Card size="small" title="Tooling Changes" className="border border-border h-full">
            {mfgOut.tooling_changes?.length ? (
              <ul className="list-disc pl-5 mb-0 text-sm">
                {mfgOut.tooling_changes.map((item, i) => (
                  <li key={i} className="mb-1">{item}</li>
                ))}
              </ul>
            ) : (
              <span className="text-xs text-muted">No tooling changes listed.</span>
            )}
          </Card>
        </Col>
        <Col xs={24} md={12}>
          <Card size="small" title="Fixture Changes" className="border border-border h-full">
            {mfgOut.fixture_changes?.length ? (
              <ul className="list-disc pl-5 mb-0 text-sm">
                {mfgOut.fixture_changes.map((item, i) => (
                  <li key={i} className="mb-1">{item}</li>
                ))}
              </ul>
            ) : (
              <span className="text-xs text-muted">No fixture changes listed.</span>
            )}
          </Card>
        </Col>
        <Col xs={24} md={12}>
          <Card size="small" title="Validation Requirements" className="border border-border h-full">
            {mfgOut.validation_requirements?.length ? (
              <ul className="list-disc pl-5 mb-0 text-sm">
                {mfgOut.validation_requirements.map((item, i) => (
                  <li key={i} className="mb-1">{item}</li>
                ))}
              </ul>
            ) : (
              <span className="text-xs text-muted">No validation gates listed.</span>
            )}
          </Card>
        </Col>
      </Row>

      {mfgOut.cycle_time_impact && (
        <div className="text-xs text-muted bg-background2 border border-border rounded-md p-3">
          <strong className="text-primary">Cycle Time Impact:</strong> {mfgOut.cycle_time_impact}
        </div>
      )}

      <DataGapsAndCitations dataGaps={mfgOut.data_gaps} citations={mfgOut.citations} />
    </div>
  );

  const isHold = costOut?.recommendation === "HOLD";
  const breakdown = costOut?.risk_breakdown;

  const costTabContent = !costOut ? (
    <Empty description="Run Role 2 Agents to calculate deterministic costs, risk score, and HOLD/PROCEED decision." />
  ) : (
    <div className="flex flex-col gap-4">
      <div className="flex flex-wrap items-center justify-between gap-3 bg-background2 border border-border rounded-lg p-4">
        <div className="flex flex-wrap items-center gap-3">
          <Tag
            color={isHold ? "error" : "success"}
            icon={isHold ? <StopOutlined /> : <CheckCircleOutlined />}
            className="m-0 py-1.5 px-4 text-base font-bold tracking-wide"
          >
            {costOut.recommendation}
          </Tag>
          <Tag color={RISK_TAG_COLORS[costOut.risk_level] || "default"} className="m-0 py-1 px-3 font-semibold">
            {costOut.risk_level} RISK ({costOut.risk_score}/100)
          </Tag>
        </div>
        <div className="flex flex-wrap gap-6">
          <Statistic
            title="Total One-Time Cost"
            value={costOut.total_one_time_cost_usd}
            precision={2}
            prefix="$"
          />
          <Statistic
            title="Unit Piece-Price Delta"
            value={costOut.unit_piece_price_delta_usd}
            precision={2}
            prefix={costOut.unit_piece_price_delta_usd >= 0 ? "+$" : "$"}
          />
        </div>
      </div>

      {costOut.forced_hold && costOut.forced_hold_reasons?.length > 0 && (
        <Alert
          type="error"
          showIcon
          message="Deterministic Forced-HOLD Triggered"
          description={
            <ul className="list-disc pl-5 mb-0 text-xs">
              {costOut.forced_hold_reasons.map((r, i) => (
                <li key={i}>{r}</li>
              ))}
            </ul>
          }
        />
      )}

      <Card size="small" title="Deterministic Weighted Risk Score (0–100)" className="border border-border rounded-lg">
        <div className="px-2 pb-2">
          <Slider
            min={0}
            max={100}
            value={costOut.risk_score}
            disabled
            marks={{ 0: "0", 25: "25 LOW", 50: "50 HIGH", 70: "70 HOLD", 100: "100" }}
          />
        </div>
        {breakdown && (
          <Row gutter={[16, 12]} className="mt-3">
            <Col xs={12} md={6}>
              <div className="text-xs text-muted mb-1">Technical / CAD ({breakdown.technical_points}/35)</div>
              <Progress
                percent={Math.round((breakdown.technical_points / 35) * 100)}
                strokeColor={RISK_COLORS[costOut.risk_level] || "#0F2942"}
                showInfo={false}
                size="small"
              />
            </Col>
            <Col xs={12} md={6}>
              <div className="text-xs text-muted mb-1">Supply Chain ({breakdown.supply_chain_points}/25)</div>
              <Progress
                percent={Math.round((breakdown.supply_chain_points / 25) * 100)}
                strokeColor="#1677FF"
                showInfo={false}
                size="small"
              />
            </Col>
            <Col xs={12} md={6}>
              <div className="text-xs text-muted mb-1">Manufacturing ({breakdown.manufacturing_points}/20)</div>
              <Progress
                percent={Math.round((breakdown.manufacturing_points / 20) * 100)}
                strokeColor="#0F2942"
                showInfo={false}
                size="small"
              />
            </Col>
            <Col xs={12} md={6}>
              <div className="text-xs text-muted mb-1">Financial ({breakdown.financial_points}/20)</div>
              <Progress
                percent={Math.round((breakdown.financial_points / 20) * 100)}
                strokeColor="#fa8c16"
                showInfo={false}
                size="small"
              />
            </Col>
          </Row>
        )}
        {breakdown?.rationale && (
          <p className="text-xs text-muted mt-3 mb-0">{breakdown.rationale}</p>
        )}
      </Card>

      <Card
        size="small"
        title={<span className="font-semibold text-primary">One-Time Cost Breakdown (Deterministic Python Sum)</span>}
        className="border border-border rounded-lg custom-table-style"
      >
        <Table
          rowKey={(r, i) => `${r.category}-${i}`}
          columns={costColumns}
          dataSource={costOut.one_time_cost_lines || []}
          size="small"
          pagination={false}
          rowClassName="compact-row"
          scroll={{ x: true }}
          summary={() => (
            <Table.Summary.Row>
              <Table.Summary.Cell index={0} colSpan={3}>
                <span className="font-bold text-primary">Total One-Time Cost (USD)</span>
              </Table.Summary.Cell>
              <Table.Summary.Cell index={3} align="right">
                <span className="font-bold text-primary">
                  ${Number(costOut.total_one_time_cost_usd || 0).toLocaleString("en-US", { minimumFractionDigits: 2, maximumFractionDigits: 2 })}
                </span>
              </Table.Summary.Cell>
            </Table.Summary.Row>
          )}
        />
      </Card>

      {costOut.assumptions?.length > 0 && (
        <Alert
          type="info"
          showIcon
          message="Cost Modeling Assumptions"
          description={
            <ul className="list-disc pl-5 mb-0 text-xs">
              {costOut.assumptions.map((a, i) => (
                <li key={i}>{a}</li>
              ))}
            </ul>
          }
        />
      )}

      <DataGapsAndCitations dataGaps={costOut.data_gaps} citations={costOut.citations} />
    </div>
  );

  const items = [
    {
      key: "supplier",
      label: (
        <span className="flex items-center gap-1.5">
          <TruckOutlined />
          Supplier
        </span>
      ),
      children: supplierTabContent,
    },
    {
      key: "manufacturing",
      label: (
        <span className="flex items-center gap-1.5">
          <ToolOutlined />
          Manufacturing
        </span>
      ),
      children: manufacturingTabContent,
    },
    {
      key: "cost-risk",
      label: (
        <span className="flex items-center gap-1.5">
          <DollarOutlined />
          Cost &amp; Risk
          {costOut && (
            <Tag
              color={isHold ? "error" : "success"}
              className="m-0 ml-1 text-[10px] font-bold"
            >
              {costOut.recommendation}
            </Tag>
          )}
        </span>
      ),
      children: costTabContent,
    },
  ];

  return (
    <Card className="border border-border rounded-lg">
      <Tabs defaultActiveKey="supplier" items={items} />
    </Card>
  );
}
