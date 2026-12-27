import { useCallback, useEffect, useState } from "react";
import { Alert, Card, Col, Row, Statistic, Table, Tabs, Tag } from "antd";
import { useNavigate } from "react-router-dom";
import AppShell from "../layouts/AppShell";
import CarModelSlot from "../components/CarModelSlot";
import DocumentLibraryTable from "../components/DocumentLibraryTable";
import EcrUploadPanel from "../components/EcrUploadPanel";
import ReportExportButtons from "../components/ReportExportButtons";
import { getCcbQueue } from "../services/ccbApi";
import { listDocuments } from "../services/documentsApi";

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

const RECOMMENDATION_COLORS = {
  PROCEED: "success",
  HOLD: "error",
};

export default function ChiefEngineerDashboard() {
  const navigate = useNavigate();
  const [bucket, setBucket] = useState("awaiting_ccb");
  const [queueState, setQueueState] = useState({
    counts: { awaiting_ccb: 0, returned: 0, finalized: 0, all: 0 },
    items: [],
  });
  const [loadingQueue, setLoadingQueue] = useState(true);
  const [queueError, setQueueError] = useState("");
  const [selectedId, setSelectedId] = useState(null);

  const [docsState, setDocsState] = useState({
    items: [],
    allowed_upload_folders: ["knowledge"],
  });
  const [loadingDocs, setLoadingDocs] = useState(true);

  const loadQueue = useCallback(async (activeBucket) => {
    setLoadingQueue(true);
    setQueueError("");
    try {
      const data = await getCcbQueue(activeBucket);
      setQueueState({
        counts: data.counts || { awaiting_ccb: 0, returned: 0, finalized: 0, all: 0 },
        items: data.items || [],
      });
    } catch (err) {
      setQueueError(err.message || "Unable to load CCB review queue.");
    } finally {
      setLoadingQueue(false);
    }
  }, []);

  const loadDocs = useCallback(async () => {
    setLoadingDocs(true);
    try {
      setDocsState(await listDocuments());
    } catch {
      // Keep UI functional
    } finally {
      setLoadingDocs(false);
    }
  }, []);

  useEffect(() => {
    loadQueue(bucket);
  }, [bucket, loadQueue]);

  useEffect(() => {
    loadDocs();
  }, [loadDocs]);

  const columns = [
    {
      title: "ECR ID",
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
          {rec.part_name || rec.requested_part_name || rec.part_id || "Unassigned"}
        </Tag>
      ),
    },
    {
      title: "Rev",
      dataIndex: "revision",
      key: "revision",
      width: 65,
      render: (v) => `v${v ?? 1}`,
    },
    {
      title: "Status",
      dataIndex: "status",
      key: "status",
      render: (v) => (
        <Tag color={STATUS_COLORS[v] || "default"} className="m-0">
          {v}
        </Tag>
      ),
    },
    {
      title: "Assigned Owner",
      dataIndex: "assigned_role",
      key: "assigned_role",
      width: 155,
      render: (v) => <span className="text-xs text-muted">{v}</span>,
    },
    {
      title: "Risk / Rec",
      key: "risk_rec",
      width: 165,
      render: (_, rec) => {
        const score = rec.role2_risk_score ?? rec.preliminary_risk_score;
        const recVal = rec.role2_recommendation;
        return (
          <div className="flex flex-wrap items-center gap-1">
            <span className="text-xs font-semibold text-primary">
              {score !== null && score !== undefined ? `${score}/100` : "—"}
            </span>
            {recVal && (
              <Tag color={RECOMMENDATION_COLORS[recVal] || "default"} className="m-0 text-[11px]">
                {recVal}
              </Tag>
            )}
          </div>
        );
      },
    },
    {
      title: "One-Time Cost",
      dataIndex: "total_one_time_cost_usd",
      key: "total_one_time_cost_usd",
      width: 130,
      render: (v) =>
        v !== null && v !== undefined
          ? `$${Number(v).toLocaleString(undefined, { maximumFractionDigits: 0 })}`
          : "—",
    },
    {
      title: "Export",
      key: "export",
      width: 145,
      render: (_, rec) => <ReportExportButtons ecrId={rec.id} compact />,
    },
  ];

  const counts = queueState.counts;

  return (
    <AppShell>
      <div className="flex flex-col gap-5 max-w-[1440px] mx-auto">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <div>
            <h1 className="text-xl font-bold text-primary montserrat-font mb-0.5">
              Chief Engineer / CCB Dashboard
            </h1>
            <p className="text-sm text-muted mb-0">
              Review consolidated ECR impact dossiers, update review comments, and approve, hold, reject, or route back.
            </p>
          </div>
          <Tag className="custom-tag-style m-0 py-1 px-3 text-xs">
            Live CCB Queue · Role 3 Governance
          </Tag>
        </div>

        <Row gutter={[16, 16]}>
          <Col xs={12} md={6}>
            <Card className="border border-border rounded-lg">
              <Statistic title="Awaiting CCB Action" value={counts.awaiting_ccb} />
            </Card>
          </Col>
          <Col xs={12} md={6}>
            <Card className="border border-border rounded-lg">
              <Statistic title="Returned for Rework" value={counts.returned} />
            </Card>
          </Col>
          <Col xs={12} md={6}>
            <Card className="border border-border rounded-lg">
              <Statistic title="Finalized (Approved / Rejected)" value={counts.finalized} />
            </Card>
          </Col>
          <Col xs={12} md={6}>
            <Card className="border border-border rounded-lg">
              <Statistic title="All Pipeline ECRs" value={counts.all} />
            </Card>
          </Col>
        </Row>

        <Card
          title={<span className="font-semibold text-primary">CCB Review Queue</span>}
          className="border border-border rounded-lg custom-table-style"
        >
          <Tabs
            activeKey={bucket}
            onChange={(key) => setBucket(key)}
            items={[
              { key: "awaiting_ccb", label: `Awaiting CCB Action (${counts.awaiting_ccb})` },
              { key: "returned", label: `Returned (${counts.returned})` },
              { key: "finalized", label: `Finalized (${counts.finalized})` },
              { key: "all", label: `All (incl. In Progress) (${counts.all})` },
            ]}
          />

          {queueError && (
            <Alert
              type="error"
              showIcon
              className="mb-3"
              message="Failed to load CCB queue"
              description={queueError}
            />
          )}

          <Table
            rowKey="id"
            columns={columns}
            dataSource={queueState.items}
            loading={loadingQueue}
            size="small"
            pagination={{ pageSize: 8 }}
            scroll={{ x: true }}
            rowClassName={(record) =>
              `compact-row cursor-pointer ${
                selectedId === record.id ? "ant-table-row-selected" : ""
              }`
            }
            onRow={(record) => ({
              onClick: () => {
                setSelectedId(record.id);
                navigate(`/ccb/ecrs/${record.id}`);
              },
            })}
          />
        </Card>

        <CarModelSlot mode="readonly" />

        <EcrUploadPanel
          allowedUploadFolders={docsState.allowed_upload_folders}
          onUploaded={loadDocs}
        />

        <DocumentLibraryTable
          items={docsState.items}
          loading={loadingDocs}
          allowedUploadFolders={docsState.allowed_upload_folders}
          onRefresh={loadDocs}
        />
      </div>
    </AppShell>
  );
}
