import { Button, Card, Descriptions, Tag } from "antd";
import { ArrowLeftOutlined } from "@ant-design/icons";
import { useNavigate, useParams } from "react-router-dom";
import AppShell from "../layouts/AppShell";
import CarModelSlot from "../components/CarModelSlot";
import { useAuth } from "../context/AuthContext";
import { PREVIEW_ECRS } from "../constants/domain";

export default function EcrDetailPlaceholderPage() {
  const { id } = useParams();
  const navigate = useNavigate();
  const { user } = useAuth();
  const ecr = PREVIEW_ECRS.find((item) => item.id === id) || {
    id,
    title: "ECR Record (Wave 1 Preview Shell)",
    part_name: "Pending data",
    revision: "v1",
    status: "PREVIEW",
    updated_at: "—",
  };

  const isDesigner = user?.role === "design_engineer";

  return (
    <AppShell>
      <div className="flex flex-col gap-5 max-w-[1440px] mx-auto">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <Button
            icon={<ArrowLeftOutlined />}
            onClick={() => navigate(user?.landing_route || "/")}
          >
            Back to Dashboard
          </Button>
          <Tag className="custom-tag-style m-0 py-1 px-3 text-xs">
            Role-Scoped Detail Shell · {user?.role_label}
          </Tag>
        </div>

        <Card
          title={<span className="font-bold text-primary">{ecr.id} — {ecr.title}</span>}
          className="border border-border rounded-lg"
        >
          <Descriptions bordered size="small" column={{ xs: 1, md: 2 }}>
            <Descriptions.Item label="Part">{ecr.part_name}</Descriptions.Item>
            <Descriptions.Item label="Revision">{ecr.revision}</Descriptions.Item>
            <Descriptions.Item label="Status">
              <Tag color="processing">{ecr.status}</Tag>
            </Descriptions.Item>
            <Descriptions.Item label="Last Updated">{ecr.updated_at}</Descriptions.Item>
          </Descriptions>
          <p className="text-sm text-muted mt-4 mb-0">
            Full AI agent outputs, comments, revision uploads, and workflow actions plug into
            this detail route in Waves 4 &amp; 5 (BL-007, BL-008, BL-009).
          </p>
        </Card>

        <CarModelSlot mode={isDesigner ? "editable" : "readonly"} />
      </div>
    </AppShell>
  );
}
