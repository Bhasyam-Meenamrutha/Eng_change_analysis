import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { beforeEach, describe, expect, it, vi } from "vitest";
import ChiefEngineerDashboard from "../src/pages/ChiefEngineerDashboard";
import CcbDocumentView from "../src/components/CcbDocumentView";
import CcbCommentEditor from "../src/components/CcbCommentEditor";
import CcbDecisionBar from "../src/components/CcbDecisionBar";
import * as ccbApi from "../src/services/ccbApi";
import * as documentsApi from "../src/services/documentsApi";

vi.mock("../src/services/ccbApi");
vi.mock("../src/services/documentsApi");
vi.mock("../src/components/CarModelSlot", () => ({
  default: ({ mode }) => (
    <div data-testid="car-model-slot" data-mode={mode}>
      3D Car Model ({mode})
    </div>
  ),
}));
vi.mock("../src/layouts/AppShell", () => ({
  default: ({ children }) => (
    <div>
      <button type="button" aria-label="Open Assistant Chat">
        Chat Assistant
      </button>
      {children}
    </div>
  ),
}));

const EXCLUDED_PHRASE = /coordinate with relevant department owners/i;

function makeSamplePackage(overrides = {}) {
  return {
    ecr: {
      id: "ecr-1",
      ecr_number: "ECR-2026-001",
      title: "Track Front Splitter Revision",
      description: "Extend splitter for downforce",
      part_id: "PART-FSP-003",
      part_name: "Front Splitter",
      scope_status: "IN_SCOPE",
      status: "SUBMITTED_TO_CCB",
      assigned_role: "chief_engineer",
      revision: 2,
      created_by: "design_engineer",
      active_analysis_id: "ana-1",
      fix_decisions: [],
      latest_supplier_run: null,
      latest_manufacturing_run: null,
      latest_cost_risk_run: null,
      ...(overrides.ecr || {}),
    },
    sections: {
      executive_summary: {
        ecr_number: "ECR-2026-001",
        part_name: "Front Splitter",
        scope_status: "IN_SCOPE",
        status: "SUBMITTED_TO_CCB",
        assigned_role: "chief_engineer",
        revision: 2,
        role2_risk_score: 74,
        role2_risk_level: "HIGH",
        role2_recommendation: "HOLD",
        total_one_time_cost_usd: 32500,
        description: "Extend splitter for downforce",
      },
      change_request: {
        scope_status: "IN_SCOPE",
        change_type: "GEOMETRY",
        summary: "Front Splitter extension adjustment",
        missing_information_flags: [],
        recommended_ecr_updates: [],
      },
      cad_bom: {
        agent_output: {
          synthesis: "Verified interference against Splash Shield.",
          cad_metrics: {
            clash_volume_mm3: 12.5,
            min_distance_mm: 0.0,
            required_clearance_mm: 3.0,
            severity_status: "CRITICAL",
          },
          affected_parts: [],
        },
        active_analysis_id: "ana-1",
        fix_decisions: [],
      },
      supplier: {
        summary: "One single-source Tier 1 supplier affected.",
        tier1_suppliers: [
          {
            name: "Apex Aero Corp",
            tier: 1,
            is_single_source: true,
            lead_time_days: 42,
            ppap_level: "Level 3",
            ppap_status: "PENDING",
            ppap_timeline_note: "6 weeks",
          },
        ],
        tier2_suppliers: [],
        single_source_alerts: [],
        data_gaps: [],
      },
      manufacturing: {
        summary: "Requires trim die insert update and CMM fixture calibration.",
        production_lines: ["Trim Line A"],
        tooling_changes: ["Splitter mold insert #3"],
        fixture_changes: ["Checking fixture CF-12"],
        validation_requirements: ["Wind tunnel & curb-strike test"],
        data_gaps: [],
      },
      cost_risk: {
        recommendation: "HOLD",
        risk_score: 74,
        risk_level: "HIGH",
        total_one_time_cost_usd: 32500,
        forced_hold: true,
        forced_hold_reasons: ["Unresolved clash (12.5 mm³)"],
        summary: "Hold pending clearance remediation.",
        one_time_cost_lines: [
          {
            category: "tooling",
            description: "Die insert rework",
            amount_usd: 32500,
            basis: "Supplier quote",
          },
        ],
      },
      audit_timeline: [
        {
          kind: "REVISION",
          revision: 1,
          timestamp: "2026-12-27T10:00:00Z",
          actor: "design_engineer",
          role: "design_engineer",
          label: "Revision v1",
          detail: "Initial submission",
        },
      ],
    },
    requires_override: true,
    override_triggers: ["COST_RISK_HOLD", "UNRESOLVED_CLASH"],
    can_decide: true,
    allowed_decisions: [
      "APPROVE",
      "HOLD",
      "REJECT",
      "SEND_BACK_TO_DESIGN_ENGINEER",
      "SEND_BACK_TO_MANAGER",
    ],
    ccb_comments: [],
    ccb_decisions: [],
    latest_ccb_decision: null,
    ...overrides,
  };
}

describe("BL-009 Role 3 CCB Review UI", () => {
  beforeEach(() => {
    vi.clearAllMocks();
    documentsApi.listDocuments.mockResolvedValue({
      items: [],
      allowed_upload_folders: ["knowledge"],
    });
    ccbApi.getCcbQueue.mockImplementation(async (bucket) => ({
      bucket,
      counts: { awaiting_ccb: 1, returned: 1, finalized: 0, all: 2 },
      items:
        bucket === "awaiting_ccb"
          ? [
              {
                id: "ecr-1",
                ecr_number: "ECR-2026-001",
                title: "Track Front Splitter Revision",
                part_name: "Front Splitter",
                revision: 2,
                status: "SUBMITTED_TO_CCB",
                assigned_role: "chief_engineer",
                role2_risk_score: 74,
                role2_recommendation: "HOLD",
                total_one_time_cost_usd: 32500,
              },
            ]
          : [],
    }));
  });

  it("loads ChiefEngineerDashboard with awaiting_ccb default and switches buckets", async () => {
    render(
      <MemoryRouter>
        <ChiefEngineerDashboard />
      </MemoryRouter>
    );

    await waitFor(() => {
      expect(ccbApi.getCcbQueue).toHaveBeenCalledWith("awaiting_ccb");
    });
    expect(await screen.findByText("ECR-2026-001")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: /open assistant chat/i })).toBeInTheDocument();

    fireEvent.click(screen.getByRole("tab", { name: /all \(incl\. in progress\)/i }));
    await waitFor(() => {
      expect(ccbApi.getCcbQueue).toHaveBeenCalledWith("all");
    });
  });

  it("renders all 7 sections, read-only 3D car model, and bans excluded phrase", () => {
    const pkg = makeSamplePackage();
    const { container } = render(<CcbDocumentView pkg={pkg} />);

    expect(container.querySelector("#ccb-section-executive")).toBeInTheDocument();
    expect(container.querySelector("#ccb-section-cr")).toBeInTheDocument();
    expect(container.querySelector("#ccb-section-cad-bom")).toBeInTheDocument();
    expect(container.querySelector("#ccb-section-supplier")).toBeInTheDocument();
    expect(container.querySelector("#ccb-section-manufacturing")).toBeInTheDocument();
    expect(container.querySelector("#ccb-section-cost-risk")).toBeInTheDocument();
    expect(container.querySelector("#ccb-section-timeline")).toBeInTheDocument();

    const carSlot = screen.getByTestId("car-model-slot");
    expect(carSlot).toHaveAttribute("data-mode", "readonly");
    expect(container.textContent).not.toMatch(EXCLUDED_PHRASE);
  });

  it("supports editing active-rev comment while locking prior-rev comment read-only", async () => {
    const onChanged = vi.fn().mockResolvedValue(undefined);
    ccbApi.updateCcbComment.mockResolvedValue({
      id: "c-v2",
      comment: "Updated active note",
      is_edited: true,
    });

    render(
      <CcbCommentEditor
        ecrId="ecr-1"
        activeRevision={2}
        onChanged={onChanged}
        comments={[
          {
            id: "c-v1",
            revision: 1,
            section_key: "cad_bom",
            comment: "Old revision note",
            is_edited: false,
            is_editable: false,
            edit_history: [],
            author_username: "chief_engineer",
            created_at: "2026-12-27T10:00:00Z",
            updated_at: "2026-12-27T10:00:00Z",
          },
          {
            id: "c-v2",
            revision: 2,
            section_key: "cost_risk",
            comment: "Active rev note",
            is_edited: true,
            is_editable: true,
            edit_history: [
              {
                previous_comment: "Earlier wording",
                edited_by: "chief_engineer",
                edited_at: "2026-12-27T12:00:00Z",
              },
            ],
            author_username: "chief_engineer",
            created_at: "2026-12-27T11:00:00Z",
            updated_at: "2026-12-27T12:00:00Z",
          },
        ]}
      />
    );

    expect(screen.getByText(/v1 · Read-Only/i)).toBeInTheDocument();
    expect(screen.getByText(/Edited ·/i)).toBeInTheDocument();

    const editButtons = screen.getAllByRole("button", { name: /edit comment/i });
    expect(editButtons).toHaveLength(1);
    fireEvent.click(editButtons[0]);

    const areas = screen.getAllByRole("textbox");
    fireEvent.change(areas[areas.length - 1], { target: { value: "Updated active note" } });
    fireEvent.click(screen.getByRole("button", { name: /save update/i }));

    await waitFor(() => {
      expect(ccbApi.updateCcbComment).toHaveBeenCalledWith(
        "ecr-1",
        "c-v2",
        "Updated active note"
      );
    });
  });

  it("requires explicit Send Back role radio selection and override acknowledgment on HOLD approve", async () => {
    const pkg = makeSamplePackage();
    const onDecided = vi.fn();
    ccbApi.submitCcbDecision.mockResolvedValue({
      decision: { to_status: "RETURNED_TO_MANAGER" },
      package: pkg,
    });

    render(<CcbDecisionBar pkg={pkg} onDecided={onDecided} />);

    // Open Send Back modal -> confirm without target does not call API
    fireEvent.click(screen.getByRole("button", { name: /send back/i }));
    fireEvent.click(screen.getByRole("button", { name: /confirm send back/i }));
    expect(ccbApi.submitCcbDecision).not.toHaveBeenCalled();

    // Select Engineering Manager + enter comment -> submits SEND_BACK_TO_MANAGER
    fireEvent.click(screen.getByLabelText(/send back to engineering manager/i));
    fireEvent.change(screen.getByPlaceholderText(/describe required changes/i), {
      target: { value: "Confirm Tier 1 PPAP timeline" },
    });
    fireEvent.click(screen.getByRole("button", { name: /confirm send back/i }));

    await waitFor(() => {
      expect(ccbApi.submitCcbDecision).toHaveBeenCalledWith("ecr-1", {
        decision: "SEND_BACK_TO_MANAGER",
        comment: "Confirm Tier 1 PPAP timeline",
        override_acknowledged: false,
      });
    });

    // Open Approve modal on HOLD/clash ECR -> blocked without checkbox & comment
    ccbApi.submitCcbDecision.mockClear();
    fireEvent.click(screen.getByRole("button", { name: /approve/i }));
    fireEvent.click(screen.getByRole("button", { name: /confirm approve/i }));
    expect(ccbApi.submitCcbDecision).not.toHaveBeenCalled();

    fireEvent.click(screen.getByRole("checkbox"));
    fireEvent.change(screen.getByPlaceholderText(/executive override justification/i), {
      target: { value: "Temporary waiver approved" },
    });
    fireEvent.click(screen.getByRole("button", { name: /confirm approve/i }));

    await waitFor(() => {
      expect(ccbApi.submitCcbDecision).toHaveBeenCalledWith("ecr-1", {
        decision: "APPROVE",
        comment: "Temporary waiver approved",
        override_acknowledged: true,
      });
    });
  });
});
