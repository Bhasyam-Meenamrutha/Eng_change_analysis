# Viewer Interface Contract: BL-006 (`BabylonCadViewer` & `/cad-viewer`)

## Backend REST Endpoints Consumed (from `specs/005-cad-engine-brep-clash/contracts/openapi.yaml`)
- `GET /api/cad/parts` → populates 6-part selector, tree, sliders, and clash scenario shortcuts
- `POST /api/cad/analyze` → executes baseline or tweaked-parameter clash check
- `GET /api/cad/analyses/{analysis_id}` → loads linked analysis snapshot
- `GET /api/cad/analyses/{analysis_id}/assets/assembly.glb` → authenticated Blob fetch (`credentials: "include"`)
- `GET /api/cad/analyses/{analysis_id}/assets/heatmap.json` → witness-point lines & clearance legend
- `POST /api/cad/analyses/{analysis_id}/apply-fix` → reloads verified preview geometry

## Route Contract
- `/cad-viewer?partId=<PART-ID>&analysisId=<ANL-ID>`
  - Allowed roles: `design_engineer`, `engineering_manager`, `chief_engineer`
  - Unauthenticated → `/login`
  - `readOnly = (user.role !== "design_engineer")`

## HITL Decision Event Payload (`onFixDecision`)
```json
{
  "analysis_id": "ANL-XXXXXXXXXX",
  "suggestion_id": "FIX-PART-FSP-003-1",
  "decision": "accepted | modify_requested | rejected",
  "parameter_changes": {
    "rear_extension_mm": { "before": 25, "after": 0, "delta": -25, "unit": "mm" }
  }
}
```
Never mutates any ECR record automatically; downstream Wave 4 (`BL-007`) persists decisions via API.
