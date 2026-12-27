import { useCallback, useEffect, useState } from "react";
import { Alert, Button, Card, Spin, Tag } from "antd";
import { ArrowLeftOutlined, CommentOutlined } from "@ant-design/icons";
import { useNavigate, useParams } from "react-router-dom";
import AppShell from "../layouts/AppShell";
import EcrRole1Panel from "../components/EcrRole1Panel";
import { getEcrDetail } from "../services/ecrApi";
import { useAuth } from "../context/AuthContext";

export default function Role1EcrDetailPage() {
  const { id } = useParams();
  const navigate = useNavigate();
  const { user } = useAuth();
  const [ecr, setEcr] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  const loadEcr = useCallback(async () => {
    setLoading(true);
    setError("");
    try {
      const data = await getEcrDetail(id);
      setEcr(data);
    } catch (err) {
      setError(err.message || "Unable to load ECR record.");
    } finally {
      setLoading(false);
    }
  }, [id]);

  useEffect(() => {
    loadEcr();
  }, [loadEcr]);

  return (
    <AppShell>
      <div className="flex flex-col gap-5 max-w-[1440px] mx-auto">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <Button
            icon={<ArrowLeftOutlined />}
            onClick={() => navigate(user?.landing_route || "/design-engineer/dashboard")}
          >
            Back to Dashboard
          </Button>
          <Tag className="custom-tag-style m-0 py-1 px-3 text-xs">
            Role 1 Detail · Change Request &amp; CAD/BOM (BL-007)
          </Tag>
        </div>

        {loading ? (
          <div className="py-12 flex justify-center">
            <Spin size="large" tip="Loading ECR workspace..." />
          </div>
        ) : error ? (
          <Alert type="error" showIcon message="Could not load ECR" description={error} />
        ) : (
          <>
            <EcrRole1Panel ecr={ecr} onUpdated={setEcr} />
            {ecr?.ccb_comments?.length > 0 && (
              <Card
                title={
                  <span className="font-semibold text-primary flex items-center gap-2">
                    <CommentOutlined /> CCB Review Comments (Read-Only)
                  </span>
                }
                className="border border-border rounded-lg"
              >
                <div className="flex flex-col gap-2">
                  {ecr.ccb_comments.map((c) => (
                    <div key={c.id} className="p-2.5 rounded border border-border bg-background2 text-xs">
                      <div className="flex flex-wrap items-center gap-1.5 mb-1">
                        <strong className="text-primary">{c.author_username}</strong>
                        <Tag className="m-0 text-[10px]">{c.section_key}</Tag>
                        <Tag className="m-0 text-[10px]">v{c.revision}</Tag>
                        {c.is_edited && (
                          <Tag color="gold" className="m-0 text-[10px]">
                            Edited
                          </Tag>
                        )}
                      </div>
                      <div className="text-sm text-primary whitespace-pre-wrap">{c.comment}</div>
                    </div>
                  ))}
                </div>
              </Card>
            )}
          </>
        )}
      </div>
    </AppShell>
  );
}
