import { ApiError, apiRequest } from "./apiClient";

const API_BASE = (import.meta.env.VITE_API_BASE_URL || "/api").replace(/\/$/, "");

export function listDocuments(params = {}) {
  const qs = new URLSearchParams();
  if (params.folder_prefix) qs.set("folder_prefix", params.folder_prefix);
  if (params.part_id) qs.set("part_id", params.part_id);
  if (params.status) qs.set("status", params.status);
  if (params.search) qs.set("search", params.search);
  const query = qs.toString();
  return apiRequest(`/documents${query ? `?${query}` : ""}`, { method: "GET" });
}

export async function uploadDocument({ file, folderPrefix, partTags = ["ALL"] }) {
  const formData = new FormData();
  formData.append("file", file);
  formData.append("folder_prefix", folderPrefix);
  formData.append("part_tags", Array.isArray(partTags) ? partTags.join(",") : partTags);

  const response = await fetch(`${API_BASE}/documents/upload`, {
    method: "POST",
    credentials: "include",
    body: formData,
  });

  const payload = await response.json().catch(() => null);
  if (!response.ok) {
    const message =
      (payload && (payload.detail || payload.message)) ||
      `Upload failed (${response.status})`;
    throw new ApiError(message, response.status, payload);
  }
  return payload;
}

export function archiveDocument(documentId) {
  return apiRequest(`/documents/${documentId}`, { method: "DELETE" });
}

export function getDownloadUrl(documentId) {
  return `${API_BASE}/documents/${documentId}/download`;
}

export function listParts() {
  return apiRequest("/data/parts", { method: "GET" });
}

export function listBomItems(partId) {
  const q = partId ? `?part_id=${encodeURIComponent(partId)}` : "";
  return apiRequest(`/data/bom${q}`, { method: "GET" });
}

export function listSuppliers(params = {}) {
  const qs = new URLSearchParams();
  if (params.tier) qs.set("tier", String(params.tier));
  if (params.single_source !== undefined) {
    qs.set("single_source", String(params.single_source));
  }
  const q = qs.toString();
  return apiRequest(`/data/suppliers${q ? `?${q}` : ""}`, { method: "GET" });
}
