# BL-006: Interactive Babylon.js 3D Viewer & Heatmap UI

| Field | Value |
|---|---|
| **Number** | BL-006 |
| **Title** | Interactive Babylon.js 3D Viewer & Heatmap UI |
| **Type** | feature |
| **Domain** | 3D Visualization |
| **Wave** | 3 |
| **Depends On** | BL-005 |

## Description

Delivers the interactive **3D Web Application viewer built with Babylon.js (Apache 2.0)** integrated into the React app shell (`BL-001`) at `/cad-viewer` **and embedded as the car design 3D model UI panel across all 3 role dashboards** (Design Engineer, Engineering Manager, and Chief Engineer / CCB). Loads exported GLB geometry and `heatmap.json` from `BL-005`, renders the **true B-Rep minimum-distance heatmap**, highlights clash bounding boxes and exact witness points, lets engineers tweak parameters and re-run checks, and supports **human-in-the-loop (HITL) automated fix suggestion review** (accept / modify / reject preview — never auto-applying).

## User Story

As an engineer or reviewer (any role), I want to inspect the 6 vehicle parts in an interactive 3D viewer, toggle the minimum-distance clash heatmap, focus straight onto interfering regions, and preview verified automated fixes before approving a change.

## Acceptance Criteria

- Given an analysis ID (or default baseline assembly of the 6 parts), when `/cad-viewer` loads, then Babylon.js renders all 6 parts smoothly (`>= 30 FPS` on standard laptop GPU) with orbit, pan, zoom, Reset View, and Focus Clash Pair controls.
- Given the user switches Display Mode between **Shaded**, **Wireframe**, **X-Ray Neighbors**, and **Min-Distance Heatmap**, when Heatmap is active, then mesh vertices color accurately according to `heatmap.json` with a clear mm color-ramp legend (Red = Clash `<= 0 mm`, Amber = Warning `< required clearance`, Green/Blue = Safe).
- Given a clash pair exists, when selected in the severity table or part tree (`.ant-tree-*` styled per CSS reference), then the camera smoothly focuses on the exact witness-point line segment `(p1, p2)` and clash bounding box.
- Given an automated fix suggestion is available, when the user clicks **Preview Fix Suggestion**, then the viewer calls `POST /api/cad/analyses/{id}/apply-fix`, reloads the verified geometry, displays updated `0.0 mm³` clash / `PASS` status, and offers explicit **HITL controls** (`Accept Fix for ECR Revision` / `Modify Parameters` / `Reject Suggestion`) emitting a callback to `BL-007` — never silently mutating an ECR.
- Given any of the 3 roles opens their dashboard or clicks into an ECR detail view, when rendered, then the **car design 3D model panel** is present directly inside the UI (editable parameter/fix controls for `design_engineer`, read-only inspection + heatmap toggle for `engineering_manager` and `chief_engineer`).
- Given the user navigates away or closes an embedded viewer, when the React component unmounts, then Babylon `Engine` and `Scene` dispose cleanly with zero WebGL/memory-leak console errors.

## Definition of Done

- [ ] FE: `BabylonCadViewer` reusable component + `/cad-viewer` route with camera toolbar, display-mode selector, heatmap mm legend, part visibility/isolate tree (6 parts), parameter slider drawer (`.ant-slider-*`, `.ant-drawer-header`), clash table (`.custom-table-style`), and **Preview Fix Suggestion** flow.
- [ ] Graceful WebGL unsupported fallback message and responsive desktop/tablet layout.
- [ ] Tests: Component mount/unmount disposal test, heatmap legend binding test, and interactive browser check across baseline → clash → heatmap → isolate → apply-fix preview.

## Out of Scope

- Internal vehicle sub-assemblies or non-listed parts (Future Scope).
- LLM-driven geometry edits (fixes always come from OpenCASCADE-verified `BL-005`).

## Open Questions / Assumptions

- Babylon.js (Apache 2.0) loaded via `@babylonjs/core` and `@babylonjs/loaders` (glTF/GLB).

## Additional Notes

- Accepts optional `readOnly` prop so Role 2 and Role 3 inspect clash/fix snapshots safely without accidentally changing Role 1 parameters.

## Technical Requirements

**Frontend:** `frontend/src/components/BabylonCadViewer.*`, `frontend/src/pages/CadViewerPage.*`, `frontend/src/services/cadApi.*`, `frontend/package.json` (`@babylonjs/core`, `@babylonjs/loaders`).

**Backend:** Consumes `BL-005` `/api/cad/*` endpoints.

## Isolation Notes

Owns `/cad-viewer` and the reusable `BabylonCadViewer` component. Reusable inside `BL-007` (Role 1) and `BL-009` (Role 3 CCB view).
