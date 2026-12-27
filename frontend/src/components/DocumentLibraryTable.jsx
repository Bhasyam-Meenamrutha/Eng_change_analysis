import { useState } from "react";
import { Button, Card, Input, Popconfirm, Select, Table, Tag, Tooltip, notification } from "antd";
import {
  DeleteOutlined,
  DownloadOutlined,
  ReloadOutlined,
  SearchOutlined,
} from "@ant-design/icons";
import { IN_SCOPE_PARTS } from "../constants/domain";
import { archiveDocument, getDownloadUrl } from "../services/documentsApi";

const STATUS_COLORS = {
  PENDING: "default",
  PROCESSING: "processing",
  INDEXED: "success",
  FAILED: "error",
};

const FOLDER_OPTIONS = ["ecr", "bom", "cad", "reference", "knowledge", "reports"];

function formatBytes(bytes = 0) {
  if (bytes < 1024) return `${bytes} B`;
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`;
  return `${(bytes / (1024 * 1024)).toFixed(2)} MB`;
}

export default function DocumentLibraryTable({
  items = [],
  loading = false,
  allowedUploadFolders = [],
  onRefresh,
}) {
  const [search, setSearch] = useState("");
  const [folderFilter, setFolderFilter] = useState("ALL");
  const [partFilter, setPartFilter] = useState("ALL");
  const [statusFilter, setStatusFilter] = useState("ALL");
  const [api, contextHolder] = notification.useNotification();

  const filtered = items.filter((doc) => {
    if (folderFilter !== "ALL" && doc.folder_prefix !== folderFilter) return false;
    if (statusFilter !== "ALL" && doc.ingestion_status !== statusFilter) return false;
    if (partFilter !== "ALL") {
      const tags = doc.part_tags || [];
      if (!tags.includes("ALL") && !tags.includes(partFilter)) return false;
    }
    if (search.trim() && !doc.filename.toLowerCase().includes(search.trim().toLowerCase())) {
      return false;
    }
    return true;
  });

  const handleArchive = async (doc) => {
    try {
      await archiveDocument(doc.id);
      api.success({
        message: "Document archived",
        description: `${doc.filename} has been removed from active listings.`,
        className: "customNotificationIcon",
      });
      onRefresh?.();
    } catch (err) {
      api.error({
        message: "Archive failed",
        description: err.message,
        className: "errorcustomNotificationIcon",
      });
    }
  };

  const columns = [
    {
      title: "File Name",
      dataIndex: "filename",
      key: "filename",
      render: (name, rec) => (
        <div>
          <div className="font-semibold text-primary">{name}</div>
          <div className="text-[11px] text-muted">
            v{rec.version} · {formatBytes(rec.size_bytes)} · {rec.uploaded_by}
          </div>
        </div>
      ),
    },
    {
      title: "Folder",
      dataIndex: "folder_prefix",
      key: "folder_prefix",
      width: 110,
      render: (folder) => <Tag className="m-0 font-medium">{folder}/</Tag>,
    },
    {
      title: "Part(s)",
      dataIndex: "part_tags",
      key: "part_tags",
      render: (tags = []) => (
        <div className="flex flex-wrap gap-1">
          {tags.map((tag) => {
            const found = IN_SCOPE_PARTS.find((p) => p.part_id === tag);
            return (
              <Tag key={tag} className="m-0 text-[11px]">
                {found ? found.part_name : tag}
              </Tag>
            );
          })}
        </div>
      ),
    },
    {
      title: "Status",
      dataIndex: "ingestion_status",
      key: "ingestion_status",
      width: 120,
      render: (st, rec) =>
        rec.error_message ? (
          <Tooltip title={rec.error_message}>
            <Tag color={STATUS_COLORS[st] || "default"} className="m-0 cursor-help">
              {st}
            </Tag>
          </Tooltip>
        ) : (
          <Tag color={STATUS_COLORS[st] || "default"} className="m-0">
            {st}
          </Tag>
        ),
    },
    {
      title: "Actions",
      key: "actions",
      width: 120,
      render: (_, rec) => {
        const canArchive = allowedUploadFolders.includes(rec.folder_prefix);
        return (
          <div className="flex items-center gap-1">
            <Tooltip title="Download">
              <a
                href={getDownloadUrl(rec.id)}
                target="_blank"
                rel="noreferrer"
                aria-label={`Download ${rec.filename}`}
              >
                <Button size="small" icon={<DownloadOutlined />} />
              </a>
            </Tooltip>
            {canArchive && (
              <Popconfirm
                title="Archive this document?"
                description="It will be hidden from active listings."
                onConfirm={() => handleArchive(rec)}
                okText="Archive"
              >
                <Button
                  size="small"
                  danger
                  icon={<DeleteOutlined />}
                  aria-label={`Archive ${rec.filename}`}
                />
              </Popconfirm>
            )}
          </div>
        );
      },
    },
  ];

  return (
    <Card
      className="border border-border rounded-lg shadow-sm custom-table-style"
      title={
        <div className="flex flex-wrap items-center justify-between gap-2">
          <span className="font-semibold text-primary">Document Library</span>
          <Button size="small" icon={<ReloadOutlined />} onClick={() => onRefresh?.()}>
            Refresh
          </Button>
        </div>
      }
    >
      {contextHolder}
      <div className="grid grid-cols-1 md:grid-cols-4 gap-3 mb-4">
        <Input
          placeholder="Search filename..."
          prefix={<SearchOutlined className="text-muted" />}
          value={search}
          onChange={(e) => setSearch(e.target.value)}
          allowClear
          aria-label="Search documents"
        />
        <Select
          aria-label="Filter by folder"
          value={folderFilter}
          onChange={setFolderFilter}
          options={[
            { label: "All folders", value: "ALL" },
            ...FOLDER_OPTIONS.map((f) => ({ label: `${f}/`, value: f })),
          ]}
        />
        <Select
          aria-label="Filter by part"
          value={partFilter}
          onChange={setPartFilter}
          options={[
            { label: "All 6 parts", value: "ALL" },
            ...IN_SCOPE_PARTS.map((p) => ({ label: p.part_name, value: p.part_id })),
          ]}
        />
        <Select
          aria-label="Filter by status"
          value={statusFilter}
          onChange={setStatusFilter}
          options={[
            { label: "All statuses", value: "ALL" },
            { label: "INDEXED", value: "INDEXED" },
            { label: "PROCESSING", value: "PROCESSING" },
            { label: "PENDING", value: "PENDING" },
            { label: "FAILED", value: "FAILED" },
          ]}
        />
      </div>

      <Table
        rowKey="id"
        columns={columns}
        dataSource={filtered}
        loading={loading}
        size="small"
        pagination={{ pageSize: 8 }}
        rowClassName="compact-row"
        scroll={{ x: true }}
      />
    </Card>
  );
}
