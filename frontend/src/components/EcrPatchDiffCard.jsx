import { useState } from "react";
import { Button, Card, Tag, notification } from "antd";
import { CheckOutlined, CopyOutlined } from "@ant-design/icons";
import { applyEcrPatch } from "../services/chatApi";

export default function EcrPatchDiffCard({ patch, canApply = false, onApplied }) {
  const [applying, setApplying] = useState(false);
  const [appliedVersion, setAppliedVersion] = useState(null);
  const [api, contextHolder] = notification.useNotification();

  if (!patch) return null;

  const handleCopy = async () => {
    const text = `Section: ${patch.section}\nBefore: ${patch.before}\nAfter: ${patch.after}\nRationale: ${patch.rationale}`;
    try {
      await navigator.clipboard?.writeText(text);
      api.info({
        message: "Suggestion copied",
        className: "infocustomNotificationIcon",
      });
    } catch {
      // Clipboard optional under jsdom/http
    }
  };

  const handleApply = async () => {
    if (!patch.target_document_id) {
      api.error({
        message: "No target ECR selected",
        description: "Upload or select an ECR document in ecr/ first.",
        className: "errorcustomNotificationIcon",
      });
      return;
    }
    setApplying(true);
    try {
      const result = await applyEcrPatch({
        target_document_id: patch.target_document_id,
        section: patch.section,
        before: patch.before || "",
        after: patch.after,
        rationale: patch.rationale,
      });
      setAppliedVersion(result.version);
      api.success({
        message: `Draft ECR updated (v${result.version})`,
        description: `${result.filename} saved to ecr/ and re-indexed.`,
        className: "customNotificationIcon",
      });
      onApplied?.(result);
    } catch (err) {
      api.error({
        message: "Could not apply patch",
        description: err.message,
        className: "errorcustomNotificationIcon",
      });
    } finally {
      setApplying(false);
    }
  };

  return (
    <Card
      size="small"
      className="mt-2 border border-secondary/40 bg-background3 rounded-lg"
      bodyStyle={{ padding: 12 }}
    >
      {contextHolder}
      <div className="flex items-center justify-between gap-2 mb-2">
        <span className="text-xs font-bold text-primary">
          Proposed ECR Edit — {patch.section}
        </span>
        <Tag className="m-0 text-[10px]">
          {appliedVersion ? `Applied v${appliedVersion}` : "Review Required"}
        </Tag>
      </div>

      <div className="grid grid-cols-1 gap-1.5 text-xs mb-2">
        <div className="p-2 rounded bg-red-50 border border-red-200 text-red-900">
          <strong>Before:</strong> {patch.before || "N/A"}
        </div>
        <div className="p-2 rounded bg-green-50 border border-green-200 text-green-900">
          <strong>After:</strong> {patch.after}
        </div>
      </div>

      <p className="text-[11px] text-muted mb-2">{patch.rationale}</p>

      <div className="flex flex-wrap gap-2">
        <Button size="small" icon={<CopyOutlined />} onClick={handleCopy}>
          Copy Suggestion
        </Button>
        {canApply && (
          <Button
            size="small"
            type="primary"
            icon={<CheckOutlined />}
            loading={applying}
            disabled={Boolean(appliedVersion)}
            onClick={handleApply}
          >
            {appliedVersion ? `Applied (v${appliedVersion})` : "Apply to Draft ECR"}
          </Button>
        )}
      </div>
    </Card>
  );
}
