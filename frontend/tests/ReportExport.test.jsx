import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";
import ReportExportButtons from "../src/components/ReportExportButtons";
import * as ccbApi from "../src/services/ccbApi";

vi.mock("../src/services/ccbApi");

describe("BL-010 ReportExportButtons", () => {
  beforeEach(() => {
    vi.clearAllMocks();
    ccbApi.exportReport.mockResolvedValue({
      filename: "ECR-2026-001-v1.pdf",
      objectKey: "reports/ecr-1/v1.pdf",
      size: 2048,
    });
    ccbApi.downloadLatestReport.mockResolvedValue({
      filename: "ECR-2026-001-v1.pdf",
      objectKey: "reports/ecr-1/v1.pdf",
      size: 2048,
    });
  });

  it("triggers Export PDF, Export Markdown, and Latest PDF downloads", async () => {
    render(<ReportExportButtons ecrId="ecr-1" />);

    fireEvent.click(screen.getByRole("button", { name: /export pdf/i }));
    await waitFor(() => {
      expect(ccbApi.exportReport).toHaveBeenCalledWith("ecr-1", "pdf");
    });

    fireEvent.click(screen.getByRole("button", { name: /export markdown/i }));
    await waitFor(() => {
      expect(ccbApi.exportReport).toHaveBeenCalledWith("ecr-1", "md");
    });

    fireEvent.click(screen.getByRole("button", { name: /latest pdf/i }));
    await waitFor(() => {
      expect(ccbApi.downloadLatestReport).toHaveBeenCalledWith("ecr-1", "pdf");
    });
  });

  it("stops event propagation in compact table mode", async () => {
    const parentClick = vi.fn();
    render(
      <div onClick={parentClick}>
        <ReportExportButtons ecrId="ecr-1" compact />
      </div>
    );

    fireEvent.click(screen.getByRole("button", { name: /export pdf/i }));
    await waitFor(() => {
      expect(ccbApi.exportReport).toHaveBeenCalledWith("ecr-1", "pdf");
    });
    expect(parentClick).not.toHaveBeenCalled();
  });
});
