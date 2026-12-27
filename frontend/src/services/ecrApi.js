import { apiRequest } from "./apiClient";

export function listEcrs(params = {}) {
  const qs = new URLSearchParams();
  if (params.status) qs.set("status", params.status);
  if (params.part_id) qs.set("part_id", params.part_id);
  const query = qs.toString();
  return apiRequest(`/ecrs${query ? `?${query}` : ""}`);
}

export function getEcrDetail(ecrId) {
  return apiRequest(`/ecrs/${encodeURIComponent(ecrId)}`);
}

export function createEcr(payload) {
  return apiRequest("/ecrs", {
    method: "POST",
    body: JSON.stringify(payload),
  });
}

export function runRole1Analysis(ecrId) {
  return apiRequest(`/ecrs/${encodeURIComponent(ecrId)}/run-role1`, {
    method: "POST",
  });
}

export function uploadEcrRevision(ecrId, { file, summary = "", proposedParameters = null }) {
  const formData = new FormData();
  formData.append("file", file);
  formData.append("summary", summary);
  if (proposedParameters && Object.keys(proposedParameters).length > 0) {
    formData.append("proposed_parameters_json", JSON.stringify(proposedParameters));
  }
  return apiRequest(`/ecrs/${encodeURIComponent(ecrId)}/revisions`, {
    method: "POST",
    body: formData,
  });
}

export function saveFixDecision(ecrId, payload) {
  return apiRequest(`/ecrs/${encodeURIComponent(ecrId)}/fix-decisions`, {
    method: "POST",
    body: JSON.stringify(payload),
  });
}

export function submitEcrToManager(ecrId, comment = "") {
  return apiRequest(`/ecrs/${encodeURIComponent(ecrId)}/submit-to-manager`, {
    method: "POST",
    body: JSON.stringify({ comment }),
  });
}

export function runRole2Analysis(ecrId) {
  return apiRequest(`/ecrs/${encodeURIComponent(ecrId)}/run-role2`, {
    method: "POST",
  });
}

export function addManagerComment(ecrId, comment) {
  return apiRequest(`/ecrs/${encodeURIComponent(ecrId)}/manager-comments`, {
    method: "POST",
    body: JSON.stringify({ comment }),
  });
}

export function returnEcrToDesignEngineer(ecrId, comment) {
  return apiRequest(`/ecrs/${encodeURIComponent(ecrId)}/return-to-design-engineer`, {
    method: "POST",
    body: JSON.stringify({ comment }),
  });
}

export function submitEcrToCcb(ecrId, comment = "") {
  return apiRequest(`/ecrs/${encodeURIComponent(ecrId)}/submit-to-ccb`, {
    method: "POST",
    body: JSON.stringify({ comment }),
  });
}
