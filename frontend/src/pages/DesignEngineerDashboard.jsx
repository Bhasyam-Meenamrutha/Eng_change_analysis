import { useCallback, useEffect, useState } from "react";
import { Card, Col, Row, Statistic, Table, Tag } from "antd";
import { useNavigate } from "react-router-dom";
import AppShell from "../layouts/AppShell";
import EcrUploadPanel from "../components/EcrUploadPanel";
import DocumentLibraryTable from "../components/DocumentLibraryTable";
import CarModelSlot from "../components/CarModelSlot";
import { IN_SCOPE_PARTS, PREVIEW_ECRS } from "../constants/domain";
import { listBomItems, listDocuments, listSuppliers } from "../services/documentsApi";

const STATUS_COLORS = {
  DRAFT: "default",
  ROLE1_READY: "processing",
  SUBMITTED_TO_MANAGER: "blue",
  SUBMITTED_TO_CCB: "gold",
};

export default function DesignEngineerDashboard() {
  const [docsState, setDocsState] = useState({
    items: [],
    allowed_upload_folders: ["ecr", "bom", "cad", "reference"],
  });
  const [bomCount, setBomCount] = useState(0);
  const [supplierCount, setSupplierCount] = useState(0);
  const [loadingDocs, setLoadingDocs] = useState(true);
  const navigate = useNavigate();

  const loadData = useCallback(async () => {
    setLoadingDocs(true);
    try {
      const [docs, bom, suppliers] = await Promise.all([
        listDocuments(),
        listBomItems(),
        listSuppliers(),
      ]);
      setDocsState(docs);
      setBomCount(bom.length);
      setSupplierCount(suppliers.length);
    } catch {
      // Keep UI functional on transient network error
    } finally {
      setLoadingDocs(false);
    }
  }, []);

  useEffect(() => {
    loadData();
  }, [loadData]);

  const columns = [
    {
      title: "ECR ID",
      dataIndex: "id",
      key: "id",
      render: (val) => <span className="font-semibold text-primary">{val}</span>,
    },
    { title: "Title", dataIndex: "title", key: "title" },
    {
      title: "Part",
      dataIndex: "part_name",
      key: "part_name",
      render: (val) => <Tag className="m-0">{val}</Tag>,
    },
    { title: "Rev", dataIndex: "revision", key: "revision", width: 70 },
    {
      title: "Status",
      dataIndex: "status",
      key: "status",
      render: (val) => <Tag color={STATUS_COLORS[val] || "default"}>{val}</Tag>,
    },
    { title: "Updated", dataIndex: "updated_at", key: "updated_at", width: 120 },
  ];

  return (
    <AppShell>
      <div className="flex flex-col gap-5 max-w-[1440px] mx-auto">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <div>
            <h1 className="text-xl font-bold text-primary montserrat-font mb-0.5">
              Design Engineer Dashboard
            </h1>
            <p className="text-sm text-muted mb-0">
              Upload ECR &amp; supporting files, manage revisions, and track status.
            </p>
          </div>
          <Tag className="custom-tag-style m-0 py-1 px-3 text-xs">
            Live Storage &amp; Data Active (BL-003)
          </Tag>
        </div>

        <Row gutter={[16, 16]}>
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
              <Statistic title="Tier 1 & 2 Suppliers" value={supplierCount} />
            </Card>
          </Col>
          <Col xs={12} md={6}>
            <Card className="border border-border rounded-lg">
              <Statistic title="In-Scope Parts" value={IN_SCOPE_PARTS.length} />
            </Card>
          </Col>
        </Row>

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

        <Card
          title={<span className="font-semibold text-primary">ECR Status Queue (Workflow in Wave 4)</span>}
          className="border border-border rounded-lg custom-table-style"
        >
          <Table
            rowKey="id"
            columns={columns}
            dataSource={PREVIEW_ECRS}
            size="small"
            pagination={{ pageSize: 5 }}
            rowClassName="compact-row cursor-pointer"
            scroll={{ x: true }}
            onRow={(record) => ({
              onClick: () => navigate(`/design-engineer/ecrs/${record.id}`),
            })}
          />
        </Card>
      </div>
    </AppShell>
  );
}
