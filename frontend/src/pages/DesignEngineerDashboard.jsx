import { useCallback, useEffect, useState } from "react";
import {
  Button,
  Card,
  Col,
  Form,
  Input,
  Modal,
  Row,
  Select,
  Statistic,
  Table,
  Tag,
  notification,
} from "antd";
import { PlusOutlined } from "@ant-design/icons";
import { useNavigate } from "react-router-dom";
import AppShell from "../layouts/AppShell";
import EcrUploadPanel from "../components/EcrUploadPanel";
import DocumentLibraryTable from "../components/DocumentLibraryTable";
import CarModelSlot from "../components/CarModelSlot";
import { IN_SCOPE_PARTS } from "../constants/domain";
import { listBomItems, listDocuments, listSuppliers } from "../services/documentsApi";
import { createEcr, listEcrs } from "../services/ecrApi";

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

export default function DesignEngineerDashboard() {
  const [docsState, setDocsState] = useState({
    items: [],
    allowed_upload_folders: ["ecr", "bom", "cad", "reference"],
  });
  const [ecrs, setEcrs] = useState([]);
  const [bomCount, setBomCount] = useState(0);
  const [supplierCount, setSupplierCount] = useState(0);
  const [loadingDocs, setLoadingDocs] = useState(true);
  const [createOpen, setCreateOpen] = useState(false);
  const [creating, setCreating] = useState(false);
  const [form] = Form.useForm();
  const [api, contextHolder] = notification.useNotification();
  const navigate = useNavigate();

  const loadData = useCallback(async () => {
    setLoadingDocs(true);
    try {
      const [docs, bom, suppliers, ecrRows] = await Promise.all([
        listDocuments(),
        listBomItems(),
        listSuppliers(),
        listEcrs(),
      ]);
      setDocsState(docs);
      setBomCount(bom.length);
      setSupplierCount(suppliers.length);
      setEcrs(ecrRows);
    } catch {
      // Keep UI functional on transient network error
    } finally {
      setLoadingDocs(false);
    }
  }, []);

  useEffect(() => {
    loadData();
  }, [loadData]);

  const handleCreateEcr = async () => {
    try {
      const values = await form.validateFields();
      setCreating(true);
      const created = await createEcr({
        title: values.title,
        description: values.description || "",
        part_id: values.part_id || null,
        requested_part_name: values.requested_part_name || null,
        active_document_id: values.active_document_id || null,
      });
      setCreateOpen(false);
      form.resetFields();
      api.success({
        message: `Created ${created.ecr_number}`,
        description: "Opening Role 1 detail workspace.",
        className: "successcustomNotificationIcon",
      });
      navigate(`/design-engineer/ecrs/${created.id}`);
    } catch (err) {
      if (err?.message) {
        api.error({
          message: "Failed to create ECR",
          description: err.message,
          className: "errorcustomNotificationIcon",
        });
      }
    } finally {
      setCreating(false);
    }
  };

  const ecrDocuments = docsState.items.filter((d) => d.folder_prefix === "ecr");

  const columns = [
    {
      title: "ECR #",
      dataIndex: "ecr_number",
      key: "ecr_number",
      render: (val) => <span className="font-semibold text-primary">{val}</span>,
    },
    { title: "Title", dataIndex: "title", key: "title" },
    {
      title: "Part",
      key: "part",
      render: (_, row) => (
        <Tag className="m-0" color={row.scope_status === "OUT_OF_SCOPE" ? "error" : "default"}>
          {row.part_name || row.requested_part_name || "Unspecified"}
        </Tag>
      ),
    },
    {
      title: "Rev",
      dataIndex: "revision",
      key: "revision",
      width: 65,
      render: (val) => `v${val}`,
    },
    {
      title: "Prelim Risk",
      key: "risk",
      width: 120,
      render: (_, row) =>
        row.preliminary_risk_score !== null && row.preliminary_risk_score !== undefined ? (
          <Tag color={RISK_COLORS[row.preliminary_risk_level] || "default"} className="m-0">
            {row.preliminary_risk_score} · {row.preliminary_risk_level}
          </Tag>
        ) : (
          <span className="text-muted text-xs">Not run</span>
        ),
    },
    {
      title: "Readiness",
      dataIndex: "readiness_indicator",
      key: "readiness_indicator",
      width: 140,
      render: (val) =>
        val ? (
          <Tag color={val === "READY_TO_SUBMIT" ? "success" : "warning"} className="m-0">
            {val}
          </Tag>
        ) : (
          "—"
        ),
    },
    {
      title: "Status",
      dataIndex: "status",
      key: "status",
      render: (val) => <Tag color={STATUS_COLORS[val] || "default"}>{val}</Tag>,
    },
    {
      title: "Updated",
      dataIndex: "updated_at",
      key: "updated_at",
      width: 120,
      render: (val) => (val ? String(val).slice(0, 10) : "—"),
    },
  ];

  return (
    <AppShell>
      {contextHolder}
      <div className="flex flex-col gap-5 max-w-[1440px] mx-auto">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <div>
            <h1 className="text-xl font-bold text-primary montserrat-font mb-0.5">
              Design Engineer Dashboard
            </h1>
            <p className="text-sm text-muted mb-0">
              Upload ECR &amp; supporting files, run Role 1 Change Request &amp; CAD/BOM agents, and submit to Engineering Manager.
            </p>
          </div>
          <div className="flex items-center gap-2">
            <Tag className="custom-tag-style m-0 py-1 px-3 text-xs">
              Role 1 Pipeline Active (BL-007)
            </Tag>
            <Button
              type="primary"
              icon={<PlusOutlined />}
              onClick={() => setCreateOpen(true)}
            >
              Create ECR
            </Button>
          </div>
        </div>

        <Row gutter={[16, 16]}>
          <Col xs={12} md={6}>
            <Card className="border border-border rounded-lg">
              <Statistic title="Active ECRs" value={ecrs.length} />
            </Card>
          </Col>
          <Col xs={12} md={6}>
            <Card className="border border-border rounded-lg">
              <Statistic title="Stored Documents" value={docsState.items.length} />
            </Card>
          </Col>
          <Col xs={12} md={6}>
            <Card className="border border-border rounded-lg">
              <Statistic title="BOM Rows" value={bomCount} />
            </Card>
          </Col>
          <Col xs={12} md={6}>
            <Card className="border border-border rounded-lg">
              <Statistic title="In-Scope Parts" value={IN_SCOPE_PARTS.length} />
            </Card>
          </Col>
        </Row>

        <Card
          title={<span className="font-semibold text-primary">ECR Status Queue (Click any row to open Role 1 workspace)</span>}
          className="border border-border rounded-lg custom-table-style"
          extra={
            <span className="text-xs text-muted">
              {supplierCount} Tier 1/2 suppliers indexed
            </span>
          }
        >
          <Table
            rowKey="id"
            loading={loadingDocs}
            columns={columns}
            dataSource={ecrs}
            size="small"
            pagination={{ pageSize: 8 }}
            rowClassName="compact-row cursor-pointer"
            scroll={{ x: true }}
            onRow={(record) => ({
              onClick: () => navigate(`/design-engineer/ecrs/${record.id}`),
            })}
          />
        </Card>

        <EcrUploadPanel
          allowedUploadFolders={docsState.allowed_upload_folders}
          onUploaded={loadData}
        />

        <DocumentLibraryTable
          items={docsState.items}
          loading={loadingDocs}
          allowedUploadFolders={docsState.allowed_upload_folders}
          onRefresh={loadData}
        />

        <CarModelSlot mode="editable" />

        <Modal
          title="Create New ECR Draft"
          open={createOpen}
          onCancel={() => setCreateOpen(false)}
          onOk={handleCreateEcr}
          confirmLoading={creating}
          okText="Create & Open"
        >
          <Form form={form} layout="vertical">
            <Form.Item
              name="title"
              label="ECR Title"
              rules={[{ required: true, min: 3, message: "Enter an ECR title (min 3 chars)." }]}
            >
              <Input placeholder="e.g., Front Splitter Leading-Edge Extension (+12mm)" />
            </Form.Item>
            <Form.Item name="part_id" label="In-Scope Target Part (optional)">
              <Select
                allowClear
                placeholder="Select one of the 6 supported parts"
                options={IN_SCOPE_PARTS.map((p) => ({
                  value: p.part_id,
                  label: `${p.part_name} (${p.part_id})`,
                }))}
              />
            </Form.Item>
            <Form.Item
              name="requested_part_name"
              label="Custom Part Name (use to test OUT_OF_SCOPE detection)"
            >
              <Input placeholder="Leave blank if selected above" />
            </Form.Item>
            <Form.Item name="active_document_id" label="Link Uploaded ECR Document (optional)">
              <Select
                allowClear
                placeholder="Choose an uploaded document from ecr/"
                options={ecrDocuments.map((d) => ({
                  value: d.id,
                  label: `${d.filename} (v${d.version})`,
                }))}
              />
            </Form.Item>
            <Form.Item name="description" label="Change Description">
              <Input.TextArea rows={3} placeholder="Proposed dimension deltas, variants, clearance notes..." />
            </Form.Item>
          </Form>
        </Modal>
      </div>
    </AppShell>
  );
}
