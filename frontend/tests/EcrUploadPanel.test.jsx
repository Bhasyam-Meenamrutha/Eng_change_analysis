import { describe, expect, it, vi } from "vitest";
import { IN_SCOPE_PARTS } from "../src/constants/domain";
import { uploadService, validateUploadFile } from "../src/services/uploadService";
import * as documentsApi from "../src/services/documentsApi";

vi.mock("../src/services/documentsApi");

describe("uploadService and 6-part scope", () => {
  it("contains exactly the 6 approved automotive parts", () => {
    expect(IN_SCOPE_PARTS.map((p) => p.part_name)).toEqual([
      "Air Intake Duct",
      "Rear Spoiler",
      "Front Splitter",
      "Splash Shield",
      "Front Grille",
      "Side Skirt",
    ]);
  });

  it("delegates valid files to documentsApi and rejects unsupported extensions", async () => {
    documentsApi.uploadDocument.mockResolvedValue({
      document: { id: "1", filename: "splitter_ecr.pdf", version: 1 },
      duplicate: false,
    });
    const validFile = new File(["hello"], "splitter_ecr.pdf", { type: "application/pdf" });
    const result = await uploadService.uploadFile({
      file: validFile,
      folderPrefix: "ecr",
      partId: "PART-FSP-003",
    });
    expect(documentsApi.uploadDocument).toHaveBeenCalledWith({
      file: validFile,
      folderPrefix: "ecr",
      partTags: ["PART-FSP-003"],
    });
    expect(result.document.filename).toBe("splitter_ecr.pdf");

    const badFile = new File(["boom"], "malware.exe", { type: "application/octet-stream" });
    expect(validateUploadFile(badFile).valid).toBe(false);
    await expect(
      uploadService.uploadFile({
        file: badFile,
        folderPrefix: "ecr",
        partId: "PART-FSP-003",
      })
    ).rejects.toThrow(/Unsupported file type/i);
  });

  it("rejects oversized document files (>25 MB)", () => {
    const big = { name: "huge.pdf", size: 26 * 1024 * 1024 };
    const result = validateUploadFile(big);
    expect(result.valid).toBe(false);
    expect(result.error).toMatch(/25 MB/i);
  });
});
