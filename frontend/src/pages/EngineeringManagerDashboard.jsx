import { useCallback, useEffect, useState } from "react";
import { Card, Col, Row, Statistic, Table, Tag } from "antd";
import { useNavigate } from "react-router-dom";
import AppShell from "../layouts/AppShell";
import CarModelSlot from "../components/CarModelSlot";
import DocumentLibraryTable from "../components/DocumentLibraryTable";
import EcrUploadPanel from "../components/EcrUploadPanel";
import { listDocuments } from "../services/documentsApi";
import { listEcrs } from "../services/ecrApi";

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

export default function EngineeringManagerDashboard() {
  const navigate = useNavigate();
  const [docsState, setDocsState] = useState({
    items: [],
    allowed_upload_folders: ["reference", "knowledge"],
  });
  const [ecrs, setEcrs] = useState([]);
  const [loading, setLoading] = useState(true);

  const loadData = useCallback(async () => {
    setLoading(true);
    try {
      const [docs, ecrRows] = await Promise.all([listDocuments(), listEcrs()]);
      setDocsState(docs);
      setEcrs(ecrRows);
    } catch {
      // Keep UI functional on transient network error
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    loadData();
  }, [loadData]);

  const queueCount = ecrs.filter((e) =>
    ["SUBMITTED_TO_MANAGER", "RETURNED_TO_MANAGER", "ROLE2_READY"].includes(e.status)
  ).length;
  const ccbCount = ecrs.filter((e) => e.status === "SUBMITTED_TO_CCB").length;

  const columns = [
    {
      title: "ECR #",
      dataIndex: "ecr_number",
      key: "ecr_number",
      width: 135,
      render: (val) => <span className="font-semibold text-primary">{val}</span>,
    },
    { title: "Title", dataIndex: "title", key: "title" },
    {
      title: "Part",
      key: "part",
      render: (_, rec) => (
        <Tag className="m-0">
          {rec.part_name || rec.requested_part_name || "Unspecified"}
        </Tag>
      ),
    },
    {
      title: "Rev",
      dataIndex: "revision",
      key: "revision",
      width: 65,
      render: (v) => `v${v}`,
    },
    {
      title: "Status",
      dataIndex: "status",
      key: "status",
      render: (v) => <Tag color={STATUS_COLORS[v] || "default"} className="m-0">{v}</Tag>,
    },
    {
      title: "Role 2 Risk",
      key: "role2_risk",
      width: 130,
      render: (_, rec) =>
        rec.role2_risk_score != null ? (
          <Tag color={RISK_COLORS[rec.role2_risk_level] || "default"} className="m-0 font-semibold">
            {rec.role2_risk_score}/100 ({rec.role2_risk_level})
          </Tag>
        ) : (
          <span className="text-xs text-muted">—</span>
        ),
    },
    {
      title: "Rec",
      dataIndex: "role2_recommendation",
      key: "role2_recommendation",
      width: 100,
      render: (v) =>
        v ? (
          <Tag color={v === "HOLD" ? "error" : "success"} className="m-0 font-bold">
            {v}
          </Tag>
        ) : (
          <span className="text-xs text-muted">—</span>
        ),
    },
    {
      title: "Updated",
      dataIndex: "updated_at",
      key: "updated_at",
      width: 120,
      render: (v) => (v ? new Date(v).toLocaleDateString() : "—"),
    },
  ];

  return (
    <AppShell>
      <div className="flex flex-col gap-5 max-w-[1440px] mx-auto">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <div>
            <h1 className="text-xl font-bold text-primary montserrat-font mb-0.5">
              Engineering Manager Review Dashboard
            </h1>
            <p className="text-sm text-muted mb-0">
              Review Supplier, Manufacturing, and Cost &amp; Risk impacts before submitting to CCB.
            </p>
          </div>
          <Tag className="custom-tag-style m-0 py-1 px-3 text-xs">
            Live Role 2 Pipeline · Supplier, Manufacturing &amp; Cost/Risk (BL-008)
          </Tag>
        </div>

        <Row gutter={[16, 16]}>
          <Col xs={12} md={6}>
            <Card className="border border-border rounded-lg">
              <Statistic title="In Review Queue" value={queueCount} />
            </Card>
          </Col>
          <Col xs={12} md={6}>
            <Card className="border border-border rounded-lg">
              <Statistic title="Sent to CCB" value={ccbCount} />
            </Card>
          </Col>
          <Col xs={12} md={6}>
            <Card className="border border-border rounded-lg">
              <Statistic title="Total ECRs" value={ecrs.length} />
            </Card>
          </Col>
          <Col xs={12} md={6}>
            <Card className="border border-border rounded-lg">
              <Statistic title="Stored Documents" value={docsState.items.length} />
            </Card>
          </Col>
        </Row>

        <Card
          title={<span className="font-semibold text-primary">ECR Status Queue (Click any row to open Role 2 detail)</span>}
          className="border border-border rounded-lg custom-table-style"
        >
          <Table
            rowKey="id"
            columns={columns}
            dataSource={ecrs}
            loading={loading}
            size="small"
            pagination={{ pageSize: 8 }}
            rowClassName="compact-row cursor-pointer"
            scroll={{ x: true }}
            onRow={(record) => ({
              onClick: () => navigate(`/manager/ecrs/${record.id}`),
            })}
          />
        </Card>

        <CarModelSlot mode="readonly" />

        <EcrUploadPanel
          allowedUploadFolders={docsState.allowed_upload_folders}
          onUploaded={loadData}
        />

        <DocumentLibraryTable
          items={docsState.items}
          loading={loading}
          allowedUploadFolders={docsState.allowed_upload_folders}
          onRefresh={loadData}
        />
      </div>
    </AppShell>
  );
}
