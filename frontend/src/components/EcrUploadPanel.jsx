import { useEffect, useState } from "react";
import { Card, Select, Tag, Upload, notification } from "antd";
import { ExclamationCircleOutlined, InboxOutlined } from "@ant-design/icons";
import { ALL_ALLOWED_EXTENSIONS, IN_SCOPE_PARTS } from "../constants/domain";
import { uploadService } from "../services/uploadService";

const FOLDER_LABELS = {
  ecr: "ECR Document (ecr/)",
  bom: "BOM Spreadsheet (bom/)",
  cad: "CAD Model (cad/)",
  reference: "Reference / Suppliers (reference/)",
  knowledge: "Knowledge Base (knowledge/)",
};

export default function EcrUploadPanel({
  allowedUploadFolders = ["ecr", "bom", "cad", "reference"],
  onUploaded,
}) {
  const [folderPrefix, setFolderPrefix] = useState(allowedUploadFolders[0] || "ecr");
  const [partId, setPartId] = useState("ALL");
  const [uploading, setUploading] = useState(false);
  const [api, contextHolder] = notification.useNotification();

  useEffect(() => {
    if (allowedUploadFolders.length > 0 && !allowedUploadFolders.includes(folderPrefix)) {
      setFolderPrefix(allowedUploadFolders[0]);
    }
  }, [allowedUploadFolders, folderPrefix]);

  if (!allowedUploadFolders.length) {
    return null;
  }

  const handleBeforeUpload = async (file) => {
    setUploading(true);
    try {
      const result = await uploadService.uploadFile({
        file,
        folderPrefix,
        partId,
      });
      if (result.duplicate) {
        api.info({
          message: "Duplicate file detected",
          description: `${result.document.filename} already exists in ${folderPrefix}/ (v${result.document.version}).`,
          className: "infocustomNotificationIcon",
        });
      } else if (result.document.ingestion_status === "FAILED") {
        api.error({
          message: "Uploaded with parsing warning",
          description: result.document.error_message || "Check Document Library status tooltip.",
          icon: <ExclamationCircleOutlined />,
          className: "errorcustomNotificationIcon",
        });
      } else {
        const extra = [];
        if (result.parsed_bom_count > 0) extra.push(`${result.parsed_bom_count} BOM rows`);
        if (result.parsed_supplier_count > 0)
          extra.push(`${result.parsed_supplier_count} supplier rows`);
        api.success({
          message: `Uploaded v${result.document.version}`,
          description: `${result.document.filename} stored in ${folderPrefix}/${extra.length ? ` (${extra.join(", ")})` : ""}`,
          className: "customNotificationIcon",
        });
      }
      onUploaded?.(result);
    } catch (err) {
      api.error({
        message: "Upload rejected",
        description: err.message,
        icon: <ExclamationCircleOutlined />,
        className: "errorcustomNotificationIcon",
      });
    } finally {
      setUploading(false);
    }
    return false;
  };

  return (
    <Card
      className="border border-border rounded-lg shadow-sm"
      title={
        <div className="flex flex-wrap items-center justify-between gap-2">
          <span className="font-semibold text-primary">Upload Engineering Documents</span>
          <Tag className="custom-tag-style m-0 py-0.5 px-2.5 text-xs">
            Persistent Storage · Role-Scoped
          </Tag>
        </div>
      }
    >
      {contextHolder}
      <div className="grid grid-cols-1 md:grid-cols-2 gap-4 mb-4">
        <div>
          <label
            htmlFor="upload-folder-select"
            className="block text-xs font-semibold text-muted mb-1"
          >
            Managed Folder
          </label>
          <Select
            id="upload-folder-select"
            aria-label="Managed Folder"
            value={folderPrefix}
            onChange={setFolderPrefix}
            className="w-full"
            options={allowedUploadFolders.map((f) => ({
              label: FOLDER_LABELS[f] || `${f}/`,
              value: f,
            }))}
          />
        </div>
        <div>
          <label
            htmlFor="upload-part-select"
            className="block text-xs font-semibold text-muted mb-1"
          >
            Target Vehicle Part (6 In-Scope Parts)
          </label>
          <Select
            id="upload-part-select"
            aria-label="Target Vehicle Part"
            value={partId}
            onChange={setPartId}
            className="w-full"
            options={[
              { label: "All 6 Parts (Shared BOM / Suppliers)", value: "ALL" },
              ...IN_SCOPE_PARTS.map((p) => ({
                label: `${p.part_name} (${p.part_id})`,
                value: p.part_id,
              })),
            ]}
          />
        </div>
      </div>

      <Upload.Dragger
        multiple={false}
        showUploadList={false}
        disabled={uploading}
        beforeUpload={handleBeforeUpload}
        accept={ALL_ALLOWED_EXTENSIONS.join(",")}
        className="bg-background2 rounded-lg"
      >
        <p className="ant-upload-drag-icon mb-2">
          <InboxOutlined className="text-secondary text-3xl" />
        </p>
        <p className="text-sm font-medium text-primary mb-1">
          {uploading
            ? "Uploading & extracting document..."
            : "Click or drag ECR, BOM, CAD, or reference files here"}
        </p>
        <p className="text-xs text-muted mb-0">
          Supported: PDF, DOCX, TXT, MD, CSV, XLSX, JSON (≤25 MB) · STEP, STP, STL, GLB (≤50 MB)
        </p>
      </Upload.Dragger>
    </Card>
  );
}
