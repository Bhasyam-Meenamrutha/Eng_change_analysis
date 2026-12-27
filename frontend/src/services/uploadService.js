import {
  ALL_ALLOWED_EXTENSIONS,
  ALLOWED_CAD_EXTENSIONS,
  IN_SCOPE_PARTS,
  MAX_CAD_SIZE_BYTES,
  MAX_DOC_SIZE_BYTES,
} from "../constants/domain";
import { uploadDocument } from "./documentsApi";

export function getFileExtension(fileName = "") {
  const idx = fileName.lastIndexOf(".");
  return idx >= 0 ? fileName.slice(idx).toLowerCase() : "";
}

export function validateUploadFile(file) {
  const ext = getFileExtension(file.name);
  if (!ALL_ALLOWED_EXTENSIONS.includes(ext)) {
    return {
      valid: false,
      error: `Unsupported file type "${ext || "unknown"}". Allowed: ${ALL_ALLOWED_EXTENSIONS.join(", ")}.`,
    };
  }
  const isCad = ALLOWED_CAD_EXTENSIONS.includes(ext);
  const maxBytes = isCad ? MAX_CAD_SIZE_BYTES : MAX_DOC_SIZE_BYTES;
  if (file.size > maxBytes) {
    const limitMb = Math.round(maxBytes / (1024 * 1024));
    return {
      valid: false,
      error: `"${file.name}" exceeds the ${limitMb} MB limit for ${isCad ? "CAD" : "document"} files.`,
    };
  }
  return { valid: true, error: null };
}

export const uploadService = {
  async uploadFile({ file, folderPrefix, partId }) {
    const validation = validateUploadFile(file);
    if (!validation.valid) {
      throw new Error(validation.error);
    }
    if (partId !== "ALL" && !IN_SCOPE_PARTS.find((p) => p.part_id === partId)) {
      throw new Error("Please select one of the 6 supported automotive parts or ALL.");
    }
    return uploadDocument({
      file,
      folderPrefix,
      partTags: [partId],
    });
  },
};
