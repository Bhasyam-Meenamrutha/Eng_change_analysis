import { useState } from "react";
import { Button, Card, Collapse, Input, Select, Tag, notification } from "antd";
import { CommentOutlined, EditOutlined, HistoryOutlined, SaveOutlined } from "@ant-design/icons";
import { addCcbComment, updateCcbComment } from "../services/ccbApi";

const SECTION_OPTIONS = [
  { value: "overall", label: "Overall Review" },
  { value: "executive_summary", label: "1. Executive Summary" },
  { value: "change_request", label: "2. Change Request" },
  { value: "cad_bom", label: "3. CAD/BOM & 3D" },
  { value: "supplier", label: "4. Supplier Tier 1/2" },
  { value: "manufacturing", label: "5. Manufacturing" },
  { value: "cost_risk", label: "6. Cost & Risk" },
  { value: "audit_timeline", label: "7. Audit Timeline" },
];

const SECTION_LABEL_MAP = Object.fromEntries(
  SECTION_OPTIONS.map((o) => [o.value, o.label])
);

export default function CcbCommentEditor({ ecrId, activeRevision, comments = [], onChanged }) {
  const [sectionKey, setSectionKey] = useState("overall");
  const [newText, setNewText] = useState("");
  const [savingNew, setSavingNew] = useState(false);

  const [editingId, setEditingId] = useState(null);
  const [editText, setEditText] = useState("");
  const [savingEdit, setSavingEdit] = useState(false);
  const [api, contextHolder] = notification.useNotification();

  const handleAdd = async () => {
    const trimmed = newText.trim();
    if (!trimmed) {
      api.warning({
        message: "Comment required",
        description: "Please enter a non-empty review comment.",
        className: "infocustomNotificationIcon",
      });
      return;
    }
    setSavingNew(true);
    try {
      await addCcbComment(ecrId, { section_key: sectionKey, comment: trimmed });
      setNewText("");
      api.success({
        message: "CCB comment added",
        className: "successcustomNotificationIcon",
      });
      if (onChanged) await onChanged();
    } catch (err) {
      api.error({
        message: "Could not add comment",
        description: err.message,
        className: "errorcustomNotificationIcon",
      });
    } finally {
      setSavingNew(false);
    }
  };

  const startEdit = (item) => {
    setEditingId(item.id);
    setEditText(item.comment);
  };

  const cancelEdit = () => {
    setEditingId(null);
    setEditText("");
  };

  const handleSaveEdit = async (commentId) => {
    const trimmed = editText.trim();
    if (!trimmed) {
      api.warning({
        message: "Comment cannot be empty",
        description: "Please enter updated comment text before saving.",
        className: "infocustomNotificationIcon",
      });
      return;
    }
    setSavingEdit(true);
    try {
      await updateCcbComment(ecrId, commentId, trimmed);
      setEditingId(null);
      setEditText("");
      api.success({
        message: "CCB comment updated",
        description: "Previous wording preserved in edit history.",
        className: "successcustomNotificationIcon",
      });
      if (onChanged) await onChanged();
    } catch (err) {
      api.error({
        message: "Could not update comment",
        description: err.message,
        className: "errorcustomNotificationIcon",
      });
    } finally {
      setSavingEdit(false);
    }
  };

  return (
    <Card
      title={
        <span className="font-semibold text-primary flex items-center gap-2">
          <CommentOutlined /> Chief Engineer Review Comments (Active Rev v{activeRevision})
        </span>
      }
      className="border border-border rounded-lg"
    >
      {contextHolder}
      <div className="flex flex-col gap-3">
        <div className="flex flex-wrap gap-2 items-center">
          <Select
            aria-label="Comment section"
            value={sectionKey}
            onChange={setSectionKey}
            options={SECTION_OPTIONS}
            className="min-w-[210px]"
          />
          <span className="text-xs text-muted">
            Current wording is shared read-only with Design Engineer &amp; Manager; edit history stays CCB-only.
          </span>
        </div>
        <Input.TextArea
          rows={3}
          value={newText}
          onChange={(e) => setNewText(e.target.value)}
          placeholder="Add overall or section-specific CCB review notes..."
        />
        <div className="flex justify-end">
          <Button type="primary" icon={<CommentOutlined />} loading={savingNew} onClick={handleAdd}>
            Add Comment
          </Button>
        </div>

        <div className="pt-3 border-t border-border flex flex-col gap-3">
          {comments.length === 0 ? (
            <div className="text-xs text-muted">No CCB review comments recorded yet.</div>
          ) : (
            comments.map((item) => {
              const isEditing = editingId === item.id;
              return (
                <div
                  key={item.id}
                  className="p-3 rounded-md border border-border bg-background2 flex flex-col gap-2"
                >
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <div className="flex flex-wrap items-center gap-1.5 text-xs">
                      <strong className="text-primary">{item.author_username}</strong>
                      <Tag className="m-0 text-[10px]">
                        {SECTION_LABEL_MAP[item.section_key] || item.section_key}
                      </Tag>
                      <Tag color={item.is_editable ? "blue" : "default"} className="m-0 text-[10px]">
                        v{item.revision}
                        {!item.is_editable ? " · Read-Only" : ""}
                      </Tag>
                      {item.is_edited && (
                        <Tag color="gold" className="m-0 text-[10px]">
                          Edited · {new Date(item.updated_at).toLocaleString()}
                        </Tag>
                      )}
                      {!item.is_edited && (
                        <span className="text-muted">
                          {new Date(item.created_at).toLocaleString()}
                        </span>
                      )}
                    </div>
                    {item.is_editable && !isEditing && (
                      <Button
                        size="small"
                        icon={<EditOutlined />}
                        onClick={() => startEdit(item)}
                      >
                        Edit Comment
                      </Button>
                    )}
                  </div>

                  {isEditing ? (
                    <div className="flex flex-col gap-2">
                      <Input.TextArea
                        rows={3}
                        value={editText}
                        onChange={(e) => setEditText(e.target.value)}
                      />
                      <div className="flex gap-2 justify-end">
                        <Button size="small" onClick={cancelEdit}>
                          Cancel
                        </Button>
                        <Button
                          size="small"
                          type="primary"
                          icon={<SaveOutlined />}
                          loading={savingEdit}
                          onClick={() => handleSaveEdit(item.id)}
                        >
                          Save Update
                        </Button>
                      </div>
                    </div>
                  ) : (
                    <div className="text-sm text-primary whitespace-pre-wrap">{item.comment}</div>
                  )}

                  {item.edit_history?.length > 0 && (
                    <Collapse
                      size="small"
                      ghost
                      items={[
                        {
                          key: "history",
                          label: (
                            <span className="text-xs text-muted flex items-center gap-1">
                              <HistoryOutlined /> Edit History ({item.edit_history.length} prior{" "}
                              {item.edit_history.length === 1 ? "version" : "versions"})
                            </span>
                          ),
                          children: (
                            <div className="flex flex-col gap-1.5 pl-2 border-l-2 border-border">
                              {item.edit_history.map((h, idx) => (
                                <div key={idx} className="text-xs text-muted">
                                  <div className="font-medium text-primary">
                                    Prior text: {h.previous_comment}
                                  </div>
                                  <div>
                                    Edited by {h.edited_by} at{" "}
                                    {new Date(h.edited_at).toLocaleString()}
                                  </div>
                                </div>
                              ))}
                            </div>
                          ),
                        },
                      ]}
                    />
                  )}
                </div>
              );
            })
          )}
        </div>
      </div>
    </Card>
  );
}
