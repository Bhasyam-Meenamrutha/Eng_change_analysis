import { useSearchParams } from "react-router-dom";
import AppShell from "../layouts/AppShell";
import BabylonCadViewer from "../components/BabylonCadViewer";
import { useAuth } from "../context/AuthContext";

export default function CadViewerPage() {
  const { user } = useAuth();
  const [params] = useSearchParams();
  const analysisId = params.get("analysisId");
  const partId = params.get("partId") || "PART-FSP-003";

  return (
    <AppShell>
      <div className="max-w-[1440px] mx-auto flex flex-col gap-4">
        <div>
          <h1 className="text-xl font-bold text-primary montserrat-font mb-0.5">
            3D CAD Clash &amp; Heatmap Viewer
          </h1>
          <p className="text-sm text-muted mb-0">
            Inspect the 6 exterior automotive parts, minimum-distance heatmap, and automated fix
            suggestions.
          </p>
        </div>
        <BabylonCadViewer
          initialPartId={partId}
          initialAnalysisId={analysisId}
          readOnly={user?.role !== "design_engineer"}
        />
      </div>
    </AppShell>
  );
}
