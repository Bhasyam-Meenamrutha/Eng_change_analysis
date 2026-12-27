import { useCallback, useEffect, useState } from "react";
import { Card, Col, Row, Statistic, Table, Tag } from "antd";
import { useNavigate } from "react-router-dom";
import AppShell from "../layouts/AppShell";
import CarModelSlot from "../components/CarModelSlot";
import DocumentLibraryTable from "../components/DocumentLibraryTable";
import EcrUploadPanel from "../components/EcrUploadPanel";
import { PREVIEW_ECRS } from "../constants/domain";
import { listDocuments } from "../services/documentsApi";

export default function ChiefEngineerDashboard() {
  const navigate = useNavigate();
  const [docsState, setDocsState] = useState({
    items: [],
    allowed_upload_folders: ["knowledge"],
  });
  const [loadingDocs, setLoadingDocs] = useState(true);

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
    loadDocs();
  }, [loadDocs]);

  const columns = [
    {
      title: "ECR ID",
      dataIndex: "id",
      key: "id",
      render: (val) => <span className="font-semibold text-primary">{val}</span>,
    },
    { title: "Title", dataIndex: "title", key: "title" },
    { title: "Part", dataIndex: "part_name", key: "part_name", render: (v) => <Tag className="m-0">{v}</Tag> },
    { title: "Rev", dataIndex: "revision", key: "revision", width: 70 },
    { title: "Status", dataIndex: "status", key: "status", render: (v) => <Tag color="gold">{v}</Tag> },
    { title: "Updated", dataIndex: "updated_at", key: "updated_at", width: 120 },
  ];

  return (
    <AppShell>
      <div className="flex flex-col gap-5 max-w-[1440px] mx-auto">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <div>
            <h1 className="text-xl font-bold text-primary montserrat-font mb-0.5">
              Chief Engineer / CCB Dashboard
            </h1>
            <p className="text-sm text-muted mb-0">
              Review consolidated ECR impact dossiers, update comments, and approve or route back.
            </p>
          </div>
          <Tag className="custom-tag-style m-0 py-1 px-3 text-xs">
            Live Documents · CCB Review wired in BL-009
          </Tag>
        </div>

        <Row gutter={[16, 16]}>
          <Col xs={12} md={8}>
            <Card className="border border-border rounded-lg">
              <Statistic title="Total Tracked ECRs" value={PREVIEW_ECRS.length} />
            </Card>
          </Col>
          <Col xs={12} md={8}>
            <Card className="border border-border rounded-lg">
              <Statistic title="Stored Documents" value={docsState.items.length} />
            </Card>
          </Col>
          <Col xs={12} md={8}>
            <Card className="border border-border rounded-lg">
              <Statistic
                title="Ready for CCB"
                value={PREVIEW_ECRS.filter((e) => e.status === "SUBMITTED_TO_CCB").length}
              />
            </Card>
          </Col>
        </Row>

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

        <Card
          title={<span className="font-semibold text-primary">CCB Review Queue (Preview)</span>}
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
              onClick: () => navigate(`/ccb/ecrs/${record.id}`),
            })}
          />
        </Card>
      </div>
    </AppShell>
  );
}
