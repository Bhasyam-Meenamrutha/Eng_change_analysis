import { apiRequest } from "./apiClient";

export function sendChatMessage(payload) {
  return apiRequest("/chat/messages", {
    method: "POST",
    body: JSON.stringify(payload),
  });
}

export function listConversations() {
  return apiRequest("/chat/conversations", { method: "GET" });
}

export function getConversation(conversationId) {
  return apiRequest(`/chat/conversations/${conversationId}`, { method: "GET" });
}

export function applyEcrPatch(payload) {
  return apiRequest("/chat/ecr-patch/apply", {
    method: "POST",
    body: JSON.stringify(payload),
  });
}

export function reindexDocument(documentId) {
  return apiRequest(`/documents/${documentId}/reindex`, { method: "POST" });
}
