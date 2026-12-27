export const IN_SCOPE_PARTS = [
  { part_id: "PART-AID-001", part_name: "Air Intake Duct" },
  { part_id: "PART-RSP-002", part_name: "Rear Spoiler" },
  { part_id: "PART-FSP-003", part_name: "Front Splitter" },
  { part_id: "PART-SSH-004", part_name: "Splash Shield" },
  { part_id: "PART-FGR-005", part_name: "Front Grille" },
  { part_id: "PART-SSK-006", part_name: "Side Skirt" },
];

export const UPLOAD_CATEGORIES = [
  "ECR Document",
  "BOM File",
  "CAD Model",
  "Reference Doc",
];

export const ALLOWED_DOC_EXTENSIONS = [".pdf", ".docx", ".txt", ".md", ".csv", ".xlsx"];
export const ALLOWED_CAD_EXTENSIONS = [".step", ".stp", ".stl", ".glb"];
export const ALL_ALLOWED_EXTENSIONS = [
  ...ALLOWED_DOC_EXTENSIONS,
  ...ALLOWED_CAD_EXTENSIONS,
];

export const MAX_DOC_SIZE_BYTES = 25 * 1024 * 1024;
export const MAX_CAD_SIZE_BYTES = 50 * 1024 * 1024;

export const ROLE_META = {
  design_engineer: {
    label: "Design Engineer (Creator)",
    shortLabel: "Design Engineer",
    landingRoute: "/design-engineer/dashboard",
    stageIndex: 1,
    description: "Upload & revise ECRs, run Change Request & CAD/BOM agents",
  },
  engineering_manager: {
    label: "Engineering Manager / Lead Reviewer",
    shortLabel: "Engineering Manager",
    landingRoute: "/manager/dashboard",
    stageIndex: 2,
    description: "Supplier, Manufacturing & Cost/Risk review",
  },
  chief_engineer: {
    label: "Chief Engineer / CCB Approver",
    shortLabel: "Chief Engineer / CCB",
    landingRoute: "/ccb/dashboard",
    stageIndex: 3,
    description: "Full consolidated review, comments & routing decision",
  },
};

export const WORKFLOW_STAGES = [
  { key: "design_engineer", label: "Design Engineer", sub: "ECR & CAD/BOM" },
  { key: "engineering_manager", label: "Eng. Manager", sub: "Supplier, Mfg, Cost" },
  { key: "chief_engineer", label: "Chief / CCB", sub: "Approve or Route" },
];

export const PREVIEW_ECRS = [
  {
    id: "ECR-2026-001",
    title: "Front Splitter Leading-Edge Extension (+15mm)",
    part_id: "PART-FSP-003",
    part_name: "Front Splitter",
    revision: "v1",
    status: "ROLE1_READY",
    updated_at: "2026-12-27",
    preview: true,
  },
  {
    id: "ECR-2026-002",
    title: "Air Intake Duct Flange Diameter Adjustment",
    part_id: "PART-AID-001",
    part_name: "Air Intake Duct",
    revision: "v2",
    status: "SUBMITTED_TO_MANAGER",
    updated_at: "2026-12-26",
    preview: true,
  },
  {
    id: "ECR-2026-003",
    title: "Rear Spoiler Stanchion Reinforcement",
    part_id: "PART-RSP-002",
    part_name: "Rear Spoiler",
    revision: "v1",
    status: "SUBMITTED_TO_CCB",
    updated_at: "2026-12-25",
    preview: true,
  },
  {
    id: "ECR-2026-004",
    title: "Splash Shield Wheel-Arch Clearance Cutout",
    part_id: "PART-SSH-004",
    part_name: "Splash Shield",
    revision: "v1",
    status: "DRAFT",
    updated_at: "2026-12-24",
    preview: true,
  },
];
