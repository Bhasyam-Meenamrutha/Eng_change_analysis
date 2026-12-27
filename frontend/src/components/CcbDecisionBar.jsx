import { useState } from "react";
import { Alert, Button, Checkbox, Input, Modal, Radio, Tag, notification } from "antd";
import {
  CheckCircleOutlined,
  CloseCircleOutlined,
  PauseCircleOutlined,
  RollbackOutlined,
} from "@ant-design/icons";
import { submitCcbDecision } from "../services/ccbApi";

export default function CcbDecisionBar({ pkg, onDecided }) {
  const ecr = pkg?.ecr || {};
  const canDecide = Boolean(pkg?.can_decide);
  const allowed = new Set(pkg?.allowed_decisions || []);
  const requiresOverride = Boolean(pkg?.requires_override);
  const overrideTriggers = pkg?.override_triggers || [];

  const [activeModal, setActiveModal] = useState(null); // APPROVE | HOLD | REJECT | SEND_BACK
  const [sendBackTarget, setSendBackTarget] = useState(null); // explicitly unselected
  const [comment, setComment] = useState("");
  const [overrideAck, setOverrideAck] = useState(false);
  const [submitting, setSubmitting] = useState(false);
  const [api, contextHolder] = notification.useNotification();

  const openModal = (kind) => {
    setComment("");
    setOverrideAck(false);
    setSendBackTarget(null);
    setActiveModal(kind);
  };

  const closeModal = () => {
    setActiveModal(null);
  };

  const handleConfirm = async () => {
    const trimmed = comment.trim();
    let decision = activeModal;

    if (activeModal === "SEND_BACK") {
      if (!sendBackTarget) {
        api.warning({
          message: "Choose recipient role",
          description: "Select either Design Engineer or Engineering Manager.",
          className: "infocustomNotificationIcon",
        });
        return;
      }
      if (!trimmed) {
        api.warning({
          message: "Comment required",
          description: "Provide clear rework guidance before sending back.",
          className: "infocustomNotificationIcon",
        });
        return;
      }
      decision = sendBackTarget;
    } else if (activeModal === "HOLD" || activeModal === "REJECT") {
      if (!trimmed) {
        api.warning({
          message: "Comment required",
          description: `A non-empty rationale is required for ${activeModal}.`,
          className: "infocustomNotificationIcon",
        });
        return;
      }
    } else if (activeModal === "APPROVE" && requiresOverride) {
      if (!overrideAck || !trimmed) {
        api.warning({
          message: "Override acknowledgment required",
          description:
            "Check the override acknowledgment box and enter justification to approve this HOLD/clashing ECR.",
          className: "infocustomNotificationIcon",
        });
        return;
      }
    }

    setSubmitting(true);
    try {
      const res = await submitCcbDecision(ecr.id, {
        decision,
        comment: trimmed || null,
        override_acknowledged: activeModal === "APPROVE" && requiresOverride ? overrideAck : false,
      });
      setActiveModal(null);
      api.success({
        message: `CCB decision recorded: ${decision}`,
        description: `Status updated to ${res.decision.to_status}.`,
        className: "successcustomNotificationIcon",
      });
      if (onDecided) onDecided(res.package);
    } catch (err) {
      api.error({
        message: "Decision rejected",
        description: err.message,
        className: "errorcustomNotificationIcon",
      });
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <>
      {contextHolder}
      <div className="sticky bottom-0 z-20 bg-white border-t border-border shadow-md px-4 py-3 rounded-lg flex flex-wrap items-center justify-between gap-3">
        <div className="flex flex-wrap items-center gap-2 text-xs">
          <span className="font-semibold text-primary">CCB Disposition Bar:</span>
          {!canDecide ? (
            <Tag className="m-0">
              Read-only — decisions enabled only in SUBMITTED_TO_CCB or ON_HOLD (current: {ecr.status})
            </Tag>
          ) : (
            <>
              <Tag color="gold" className="m-0">
                Active Rev v{ecr.revision}
              </Tag>
              {requiresOverride && (
                <Tag color="error" className="m-0">
                  Override Required ({overrideTriggers.join(", ")})
                </Tag>
              )}
            </>
          )}
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <Button
            icon={<RollbackOutlined />}
            disabled={!canDecide}
            onClick={() => openModal("SEND_BACK")}
          >
            Send Back
          </Button>
          <Button
            icon={<PauseCircleOutlined />}
            disabled={!canDecide || !allowed.has("HOLD")}
            onClick={() => openModal("HOLD")}
          >
            Hold
          </Button>
          <Button
            danger
            icon={<CloseCircleOutlined />}
            disabled={!canDecide || !allowed.has("REJECT")}
            onClick={() => openModal("REJECT")}
          >
            Reject
          </Button>
          <Button
            type="primary"
            icon={<CheckCircleOutlined />}
            disabled={!canDecide || !allowed.has("APPROVE")}
            onClick={() => openModal("APPROVE")}
          >
            Approve
          </Button>
        </div>
      </div>

      <Modal
        title={
          activeModal === "SEND_BACK"
            ? "Send Back ECR for Rework"
            : activeModal === "APPROVE"
              ? "Approve ECR"
              : activeModal === "HOLD"
                ? "Place ECR On Hold"
                : "Reject ECR"
        }
        open={Boolean(activeModal)}
        onCancel={closeModal}
        footer={
          <div className="ant-popconfirm-buttons gap-2">
            <Button onClick={closeModal}>Cancel</Button>
            <Button
              type="primary"
              danger={activeModal === "REJECT"}
              loading={submitting}
              onClick={handleConfirm}
            >
              Confirm {activeModal === "SEND_BACK" ? "Send Back" : activeModal}
            </Button>
          </div>
        }
      >
        <div className="flex flex-col gap-3">
          {activeModal === "SEND_BACK" && (
            <div>
              <div className="text-xs font-semibold text-primary mb-2">
                Select target role (required):
              </div>
              <Radio.Group
                className="custom-radio-group flex flex-col gap-2"
                value={sendBackTarget}
                onChange={(e) => setSendBackTarget(e.target.value)}
              >
                <Radio value="SEND_BACK_TO_DESIGN_ENGINEER">
                  Send back to Design Engineer (Role 1)
                </Radio>
                <Radio value="SEND_BACK_TO_MANAGER">
                  Send back to Engineering Manager (Role 2)
                </Radio>
              </Radio.Group>
            </div>
          )}

          {activeModal === "APPROVE" && requiresOverride && (
            <Alert
              type="error"
              showIcon
              message="High-Risk / Clash Override Required"
              description={
                <div className="flex flex-col gap-2 mt-1">
                  <div className="text-xs">
                    Triggers: <strong>{overrideTriggers.join(", ")}</strong>
                  </div>
                  <Checkbox
                    checked={overrideAck}
                    onChange={(e) => setOverrideAck(e.target.checked)}
                  >
                    I acknowledge the HOLD recommendation / unresolved clash and approve with executive override.
                  </Checkbox>
                </div>
              }
            />
          )}

          <div>
            <div className="text-xs font-semibold text-primary mb-1">
              {activeModal === "APPROVE" && !requiresOverride
                ? "Approval comment (optional):"
                : "Mandatory rationale / comment:"}
            </div>
            <Input.TextArea
              rows={4}
              value={comment}
              onChange={(e) => setComment(e.target.value)}
              placeholder={
                activeModal === "SEND_BACK"
                  ? "Describe required changes clearly for the receiving role..."
                  : activeModal === "APPROVE" && requiresOverride
                    ? "Enter executive override justification..."
                    : "Enter decision rationale..."
              }
            />
          </div>
        </div>
      </Modal>
    </>
  );
}
