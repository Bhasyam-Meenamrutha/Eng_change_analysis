import { useEffect, useState } from "react";
import { Button, Drawer, Input, Popover, Select, Tabs, Tag } from "antd";
import { PlusOutlined, SendOutlined } from "@ant-design/icons";
import { IN_SCOPE_PARTS } from "../constants/domain";
import { getConversation, listConversations, sendChatMessage } from "../services/chatApi";
import TypingIndicator from "./TypingIndicator";
import EcrPatchDiffCard from "./EcrPatchDiffCard";

const STARTER_PROMPTS = {
  ask: [
    "Which Tier 1 & Tier 2 suppliers supply Front Splitter?",
    "Explain the Air Intake Duct BOM hierarchy",
    "Which suppliers are single-source risks?",
  ],
  ecr_assist: [
    "Change Front Splitter extension from 45mm to 60mm",
    "Update Rear Spoiler stanchion angle from 4 deg to 8 deg",
  ],
};

export default function RagChatDrawer({ open, onClose, userRole }) {
  const [mode, setMode] = useState("ask");
  const [folderFilter, setFolderFilter] = useState("ALL");
  const [partFilter, setPartFilter] = useState("ALL");
  const [conversations, setConversations] = useState([]);
  const [activeConvId, setActiveConvId] = useState(null);
  const [messages, setMessages] = useState([]);
  const [input, setInput] = useState("");
  const [sending, setSending] = useState(false);
  const [errorText, setErrorText] = useState("");

  const canApplyPatch = userRole === "design_engineer";

  const refreshConversations = async () => {
    try {
      const list = await listConversations();
      setConversations(list);
    } catch {
      // Ignore transient history error
    }
  };

  useEffect(() => {
    if (open) {
      refreshConversations();
    }
  }, [open]);

  const handleSelectConversation = async (convId) => {
    setActiveConvId(convId);
    setErrorText("");
    try {
      const detail = await getConversation(convId);
      setMessages(detail.messages || []);
    } catch (err) {
      setErrorText(err.message || "Could not load conversation.");
    }
  };

  const handleNewConversation = () => {
    setActiveConvId(null);
    setMessages([]);
    setErrorText("");
  };

  const handleSend = async (overrideText) => {
    const text = (overrideText ?? input).trim();
    if (!text || sending) return;
    setErrorText("");
    setInput("");
    setSending(true);

    const tempUser = {
      id: `tmp-${Date.now()}`,
      direction: "user",
      mode,
      content: text,
      citations: [],
    };
    setMessages((prev) => [...prev, tempUser]);

    try {
      const reply = await sendChatMessage({
        conversation_id: activeConvId || undefined,
        message: text,
        mode,
        folder_filter: folderFilter === "ALL" ? undefined : folderFilter,
        part_filter: partFilter === "ALL" ? undefined : partFilter,
      });
      setActiveConvId(reply.conversation_id);
      setMessages((prev) => [
        ...prev,
        {
          id: reply.message_id,
          direction: "assistant",
          mode: reply.mode,
          content: reply.answer,
          citations: reply.citations || [],
          suggested_ecr_patch: reply.suggested_ecr_patch || null,
        },
      ]);
      refreshConversations();
    } catch (err) {
      setErrorText(err.message || "Failed to get response.");
    } finally {
      setSending(false);
    }
  };

  return (
    <Drawer
      title={<span className="text-white font-semibold">BOM &amp; ECR Assistant</span>}
      placement="right"
      width={480}
      onClose={onClose}
      open={open}
      extra={
        <Button
          size="small"
          icon={<PlusOutlined />}
          onClick={handleNewConversation}
        >
          New Chat
        </Button>
      }
    >
      <div className="flex flex-col h-full gap-3">
        <Tabs
          activeKey={mode}
          onChange={setMode}
          size="small"
          items={[
            { key: "ask", label: "BOM & Docs Q&A" },
            { key: "ecr_assist", label: "ECR Edit Assistant" },
          ]}
        />

        <div className="grid grid-cols-2 gap-2">
          <Select
            size="small"
            aria-label="Chat folder filter"
            value={folderFilter}
            onChange={setFolderFilter}
            options={[
              { label: "All folders", value: "ALL" },
              { label: "ecr/", value: "ecr" },
              { label: "bom/", value: "bom" },
              { label: "cad/", value: "cad" },
              { label: "reference/", value: "reference" },
              { label: "knowledge/", value: "knowledge" },
            ]}
          />
          <Select
            size="small"
            aria-label="Chat part filter"
            value={partFilter}
            onChange={setPartFilter}
            options={[
              { label: "All 6 parts", value: "ALL" },
              ...IN_SCOPE_PARTS.map((p) => ({ label: p.part_name, value: p.part_id })),
            ]}
          />
        </div>

        {conversations.length > 0 && (
          <Select
            size="small"
            allowClear
            placeholder="Conversation history..."
            aria-label="Conversation history"
            value={activeConvId}
            onChange={(val) => (val ? handleSelectConversation(val) : handleNewConversation())}
            options={conversations.map((c) => ({
              label: c.title,
              value: c.conversation_id,
            }))}
          />
        )}

        {/* Messages area */}
        <div className="flex-1 overflow-y-auto border border-border rounded-lg p-3 bg-background2 min-h-[280px] flex flex-col gap-3">
          {messages.length === 0 && (
            <div className="flex flex-col gap-2">
              <p className="text-xs text-muted mb-1">
                {mode === "ask"
                  ? "Ask about car BOM hierarchy, Tier 1/2 suppliers, CAD metadata, or uploaded ECRs:"
                  : "Describe an ECR change to draft a reviewable Before vs After diff:"}
              </p>
              <div className="flex flex-wrap gap-1.5">
                {STARTER_PROMPTS[mode].map((prompt) => (
                  <button
                    key={prompt}
                    type="button"
                    onClick={() => handleSend(prompt)}
                    className="custom-tag-style text-xs cursor-pointer hover:border-secondary hover:text-secondary text-left"
                  >
                    {prompt}
                  </button>
                ))}
              </div>
            </div>
          )}

          {messages.map((msg) => (
            <div
              key={msg.id}
              className={`p-3 rounded-lg text-xs leading-relaxed ${
                msg.direction === "user"
                  ? "bg-primary text-white self-end max-w-[85%]"
                  : "bg-white border border-border text-primary self-start max-w-[95%] markdown-style"
              }`}
            >
              <div className="whitespace-pre-wrap">{msg.content}</div>

              {msg.direction === "assistant" && msg.citations?.length > 0 && (
                <div className="flex flex-wrap gap-1.5 mt-2 pt-2 border-t border-border/60">
                  {msg.citations.map((cit, idx) => (
                    <Popover
                      key={`${cit.document_id}-${idx}`}
                      title={`${cit.filename} (${cit.location_label})`}
                      content={
                        <div className="max-w-xs text-xs text-primary whitespace-pre-wrap">
                          {cit.excerpt}
                        </div>
                      }
                      trigger="click"
                    >
                      <Tag className="m-0 cursor-pointer hover:border-secondary text-[10px]">
                        {cit.filename} · {cit.location_label}
                      </Tag>
                    </Popover>
                  ))}
                </div>
              )}

              {msg.direction === "assistant" && msg.suggested_ecr_patch && (
                <EcrPatchDiffCard
                  patch={msg.suggested_ecr_patch}
                  canApply={canApplyPatch}
                />
              )}
            </div>
          ))}

          {sending && (
            <div className="self-start bg-white border border-border rounded-lg px-3 py-1">
              <TypingIndicator />
            </div>
          )}
        </div>

        {errorText && (
          <div className="text-xs text-red-600" role="alert">
            {errorText}
          </div>
        )}

        <div className="flex gap-2">
          <Input
            aria-label="Chat message input"
            placeholder={
              mode === "ask"
                ? "Ask about BOM, suppliers, or ECR files..."
                : "Describe the ECR edit you want to draft..."
            }
            value={input}
            onChange={(e) => setInput(e.target.value)}
            onPressEnter={() => handleSend()}
            disabled={sending}
          />
          <Button
            type="primary"
            icon={<SendOutlined />}
            onClick={() => handleSend()}
            disabled={!input.trim() || sending}
            aria-label="Send message"
          />
        </div>
      </div>
    </Drawer>
  );
}
