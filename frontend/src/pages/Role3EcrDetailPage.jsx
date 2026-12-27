import { useCallback, useEffect, useState } from "react";
import { Alert, Button, Spin, Tag } from "antd";
import { ArrowLeftOutlined } from "@ant-design/icons";
import { useNavigate, useParams } from "react-router-dom";
import AppShell from "../layouts/AppShell";
import CcbDocumentView from "../components/CcbDocumentView";
import CcbCommentEditor from "../components/CcbCommentEditor";
import CcbDecisionBar from "../components/CcbDecisionBar";
import ReportExportButtons from "../components/ReportExportButtons";
import { getCcbEcrPackage } from "../services/ccbApi";

export default function Role3EcrDetailPage() {
  const { id } = useParams();
  const navigate = useNavigate();
  const [pkg, setPkg] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  const loadPackage = useCallback(async () => {
    setLoading(true);
    setError("");
    try {
      const data = await getCcbEcrPackage(id);
      setPkg(data);
    } catch (err) {
      setError(err.message || "Unable to load consolidated CCB package.");
    } finally {
      setLoading(false);
    }
  }, [id]);

  useEffect(() => {
    loadPackage();
  }, [loadPackage]);

  const ecr = pkg?.ecr || {};

  return (
    <AppShell>
      <div className="flex flex-col gap-5 max-w-[1440px] mx-auto pb-8">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <Button icon={<ArrowLeftOutlined />} onClick={() => navigate("/ccb/dashboard")}>
            Back to CCB Dashboard
          </Button>
          <div className="flex flex-wrap items-center gap-2">
            {ecr.id && <ReportExportButtons ecrId={ecr.id} />}
            <Tag className="custom-tag-style m-0 py-1 px-3 text-xs">
              Role 3 Consolidated Document · CCB Governance (BL-009)
            </Tag>
          </div>
        </div>

        {loading ? (
          <div className="py-12 flex justify-center">
            <Spin size="large" tip="Loading consolidated CCB review package..." />
          </div>
        ) : error ? (
          <Alert type="error" showIcon message="Could not load CCB dossier" description={error} />
        ) : (
          <>
            {pkg.requires_override && pkg.can_decide && (
              <Alert
                type="error"
                showIcon
                message="Override Safeguard Active"
                description={`This ECR carries active override triggers (${pkg.override_triggers.join(", ")}). Approving requires explicit override acknowledgment and justification comment.`}
              />
            )}

            <CcbDocumentView pkg={pkg} />

            <CcbCommentEditor
              ecrId={ecr.id}
              activeRevision={ecr.revision}
              comments={pkg.ccb_comments || []}
              onChanged={loadPackage}
            />

            <CcbDecisionBar pkg={pkg} onDecided={(updatedPkg) => setPkg(updatedPkg)} />
          </>
        )}
      </div>
    </AppShell>
  );
}
