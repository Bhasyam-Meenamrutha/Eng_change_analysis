import { apiRequest } from "./apiClient";

const API_BASE = import.meta.env.VITE_API_BASE_URL || "/api";

function _parseFilename(contentDisposition, fallback) {
  if (!contentDisposition) return fallback;
  const match = /filename="([^"]+)"/i.exec(contentDisposition);
  if (!match) return fallback;
  return match[1].replace(/[\\/\r\n"]/g, "_");
}

function _triggerBrowserDownload(blob, filename) {
  const url = URL.createObjectURL(blob);
  const link = document.createElement("a");
  link.href = url;
  link.download = filename;
  document.body.appendChild(link);
  link.click();
  link.remove();
  URL.revokeObjectURL(url);
}

async function _fetchReportBlob(path, { method = "GET", fallbackFilename }) {
  const res = await fetch(`${API_BASE}${path}`, {
    method,
    credentials: "include",
    headers: {
      Accept: "*/*",
    },
  });
  if (!res.ok) {
    let detail = `Report request failed (${res.status}).`;
    try {
      const json = await res.json();
      if (json?.detail) detail = json.detail;
    } catch {
      // keep default detail
    }
    throw new Error(detail);
  }
  const blob = await res.blob();
  const filename = _parseFilename(
    res.headers.get("Content-Disposition"),
    fallbackFilename
  );
  const objectKey = res.headers.get("X-Report-Object-Key") || "";
  _triggerBrowserDownload(blob, filename);
  return { filename, objectKey, size: blob.size };
}

export function getCcbQueue(bucket = "awaiting_ccb") {
  const qs = new URLSearchParams({ bucket });
  return apiRequest(`/ccb/queue?${qs.toString()}`);
}

export function getCcbEcrPackage(ecrId) {
  return apiRequest(`/ccb/ecrs/${encodeURIComponent(ecrId)}`);
}

export function addCcbComment(ecrId, { section_key = "overall", comment }) {
  return apiRequest(`/ccb/ecrs/${encodeURIComponent(ecrId)}/comments`, {
    method: "POST",
    body: JSON.stringify({ section_key, comment }),
  });
}

export function updateCcbComment(ecrId, commentId, comment) {
  return apiRequest(
    `/ccb/ecrs/${encodeURIComponent(ecrId)}/comments/${encodeURIComponent(commentId)}`,
    {
      method: "PATCH",
      body: JSON.stringify({ comment }),
    }
  );
}

export function submitCcbDecision(ecrId, payload) {
  return apiRequest(`/ccb/ecrs/${encodeURIComponent(ecrId)}/decision`, {
    method: "POST",
    body: JSON.stringify(payload),
  });
}

export function exportReport(ecrId, format = "pdf") {
  return _fetchReportBlob(
    `/ccb/ecrs/${encodeURIComponent(ecrId)}/report?format=${encodeURIComponent(format)}`,
    {
      method: "POST",
      fallbackFilename: `ecr-report.${format}`,
    }
  );
}

export function downloadLatestReport(ecrId, format = "pdf") {
  return _fetchReportBlob(
    `/ccb/ecrs/${encodeURIComponent(ecrId)}/report/latest?format=${encodeURIComponent(format)}`,
    {
      method: "GET",
      fallbackFilename: `ecr-report-latest.${format}`,
    }
  );
}
