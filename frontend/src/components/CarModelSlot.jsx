import BabylonCadViewer from "./BabylonCadViewer";

export default function CarModelSlot({
  mode = "readonly",
  analysisId = null,
  partId = "PART-FSP-003",
  onAnalysisChange,
  onFixDecision,
}) {
  return (
    <BabylonCadViewer
      initialPartId={partId}
      initialAnalysisId={analysisId}
      readOnly={mode !== "editable"}
      compact
      onAnalysisChange={onAnalysisChange}
      onFixDecision={onFixDecision}
    />
  );
}
