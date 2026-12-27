import { fireEvent, render, screen } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";
import BabylonCadViewer from "../src/components/BabylonCadViewer";
import * as cadApi from "../src/services/cadApi";

vi.mock("../src/services/cadApi");

describe("BabylonCadViewer", () => {
  beforeEach(() => {
    vi.clearAllMocks();
    cadApi.listCadParts.mockResolvedValue({
      parts: [
        {
          part_id: "PART-FSP-003",
          part_name: "Front Splitter",
          parameters: [
            {
              name: "rear_extension_mm",
              label: "Rear Extension",
              unit: "mm",
              default: 0,
              min_value: -20,
              max_value: 50,
              step: 1,
            },
          ],
        },
        {
          part_id: "PART-SSH-004",
          part_name: "Splash Shield",
          parameters: [],
        },
      ],
      scenarios: {
        splitter_into_splash_shield: {
          part_id: "PART-FSP-003",
          parameters: { rear_extension_mm: 25 },
        },
      },
    });
    cadApi.runCadAnalysis.mockResolvedValue({
      analysis_id: "ANL-TEST-1",
      modified_part_id: "PART-FSP-003",
      modified_part_name: "Front Splitter",
      parameters_applied: { rear_extension_mm: 25 },
      overall_status: "CRITICAL",
      clash_count: 1,
      warning_count: 0,
      max_clash_volume_mm3: 1500,
      worst_min_distance_mm: 0,
      engine_backend: "analytical_dev_fallback",
      verified_by_occt: false,
      pairs: [
        {
          neighbor_part_id: "PART-SSH-004",
          neighbor_part_name: "Splash Shield",
          status: "CRITICAL",
          clash_volume_mm3: 1500,
          min_distance_mm: 0,
          required_clearance_mm: 4.5,
          witness_point_a: [1850, 0, 140],
          witness_point_b: [1850, 0, 140],
        },
      ],
      fix_suggestions: [
        {
          suggestion_id: "FIX-PART-FSP-003-1",
          rank: 1,
          target_part_id: "PART-FSP-003",
          parameter_changes: {
            rear_extension_mm: { before: 25, after: 0, delta: -25, unit: "mm" },
          },
          projected_min_distance_mm: 10,
          projected_clash_volume_mm3: 0,
          deviation_score: 0.35,
          rationale: "Reduce rear_extension_mm to 0 mm.",
          verified_by_occt: false,
        },
      ],
    });
    cadApi.fetchHeatmapJson.mockResolvedValue({
      required_clearance_mm: 4.5,
      witness_segments: [],
    });
  });

  it("renders heatmap legend, WebGL fallback, clash results, and HITL fix controls", async () => {
    const onDecision = vi.fn();
    render(<BabylonCadViewer onFixDecision={onDecision} />);

    expect(await screen.findByText(/WebGL 3D rendering unavailable/i)).toBeInTheDocument();
    expect(screen.getByText(/Min-Distance Heatmap:/i)).toBeInTheDocument();
    expect(screen.getByText(/FIX-PART-FSP-003-1/i)).toBeInTheDocument();
    expect(screen.getByRole("button", { name: /run clash check/i })).toBeInTheDocument();

    fireEvent.click(screen.getByRole("button", { name: /accept/i }));
    expect(onDecision).toHaveBeenCalledWith(
      expect.objectContaining({
        suggestion_id: "FIX-PART-FSP-003-1",
        decision: "accepted",
      })
    );
  });

  it("hides parameter sliders and HITL mutating buttons in readOnly mode", async () => {
    render(<BabylonCadViewer readOnly />);
    expect(await screen.findByText(/FIX-PART-FSP-003-1/i)).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: /run clash check/i })).not.toBeInTheDocument();
    expect(screen.queryByRole("button", { name: /accept/i })).not.toBeInTheDocument();
  });
});
