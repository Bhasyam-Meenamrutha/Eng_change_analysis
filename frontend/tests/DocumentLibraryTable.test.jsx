import { fireEvent, render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import DocumentLibraryTable from "../src/components/DocumentLibraryTable";

const SAMPLE_DOCS = [
  {
    id: "d1",
    filename: "sample_bom.csv",
    folder_prefix: "bom",
    part_tags: ["ALL"],
    size_bytes: 2048,
    uploaded_by: "system_seed",
    ingestion_status: "INDEXED",
    version: 1,
  },
  {
    id: "d2",
    filename: "splitter_ecr.md",
    folder_prefix: "ecr",
    part_tags: ["PART-FSP-003"],
    size_bytes: 1024,
    uploaded_by: "design_engineer",
    ingestion_status: "FAILED",
    error_message: "Parse error",
    version: 2,
  },
];

describe("DocumentLibraryTable", () => {
  it("filters by filename and shows archive buttons only for allowed folders", () => {
    render(
      <DocumentLibraryTable
        items={SAMPLE_DOCS}
        allowedUploadFolders={["ecr"]}
      />
    );

    expect(screen.getByText("sample_bom.csv")).toBeInTheDocument();
    expect(screen.getByText("splitter_ecr.md")).toBeInTheDocument();

    // Only ecr/ allows archive for this caller
    expect(screen.getByRole("button", { name: /archive splitter_ecr\.md/i })).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: /archive sample_bom\.csv/i })).not.toBeInTheDocument();

    fireEvent.change(screen.getByLabelText("Search documents"), {
      target: { value: "splitter" },
    });
    expect(screen.queryByText("sample_bom.csv")).not.toBeInTheDocument();
    expect(screen.getByText("splitter_ecr.md")).toBeInTheDocument();
  });
});
