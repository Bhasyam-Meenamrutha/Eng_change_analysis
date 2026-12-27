import { useState } from "react";
import { Button } from "antd";
import { MessageOutlined } from "@ant-design/icons";
import { useAuth } from "../context/AuthContext";
import RagChatDrawer from "./RagChatDrawer";

export default function ChatAssistantSlot() {
  const [open, setOpen] = useState(false);
  const { user } = useAuth();

  return (
    <>
      <Button
        icon={<MessageOutlined />}
        onClick={() => setOpen(true)}
        className="custom-height border-border text-primary font-medium"
      >
        BOM &amp; ECR Assistant
      </Button>
      <RagChatDrawer
        open={open}
        onClose={() => setOpen(false)}
        userRole={user?.role}
      />
    </>
  );
}
