import { apiRequest } from "./apiClient";

const API_BASE = (import.meta.env.VITE_API_BASE_URL || "/api").replace(/\/$/, "");

export function listCadParts() {
  return apiRequest("/cad/parts", { method: "GET" });
}

export function runCadAnalysis({
  partId,
  parameters = null,
  includeFixSuggestions = true,
}) {
  return apiRequest("/cad/analyze", {
    method: "POST",
    body: JSON.stringify({
      part_id: partId,
      parameters,
      include_fix_suggestions: includeFixSuggestions,
    }),
  });
}

export function getCadAnalysis(analysisId) {
  return apiRequest(`/cad/analyses/${analysisId}`, { method: "GET" });
}

export function applyCadFix(analysisId, suggestionId) {
  return apiRequest(`/cad/analyses/${analysisId}/apply-fix`, {
    method: "POST",
    body: JSON.stringify({ suggestion_id: suggestionId }),
  });
}

export async function fetchHeatmapJson(analysisId) {
  return apiRequest(`/cad/analyses/${analysisId}/assets/heatmap.json`, {
    method: "GET",
  });
}

export async function fetchGlbBlobUrl(analysisId) {
  const response = await fetch(
    `${API_BASE}/cad/analyses/${analysisId}/assets/assembly.glb`,
    { credentials: "include" }
  );
  if (!response.ok) {
    throw new Error(`Failed to fetch 3D geometry (${response.status})`);
  }
  const blob = await response.blob();
  return URL.createObjectURL(blob);
}
