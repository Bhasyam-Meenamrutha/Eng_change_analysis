# Feature Specification: Interactive Babylon.js 3D Viewer & Heatmap UI (BL-006)

**Feature Branch**: `006-babylonjs-3d-viewer` | **Created**: 2026-12-27 | **Status**: Approved

## Clarifications
### Session 2026-12-27
- Q: Which roles see the car design 3D model? → A: All 3 roles directly inside their dashboards (`CarModelSlot.jsx`) plus dedicated `/cad-viewer` route. `design_engineer` gets editable parameter sliders & HITL fix controls; `engineering_manager` and `chief_engineer` get read-only inspection, display modes, part tree, and heatmap/clash focus.
- Q: How does HITL automated fix preview behave? → A: Clicking **Preview Fix** calls `POST /api/cad/analyses/{id}/apply-fix` and reloads geometry. Explicit **Accept Fix**, **Modify Parameters**, and **Reject Suggestion** buttons emit `onFixDecision` callback without silently mutating any ECR.

## Requirements
- **FR-001**: Load exported `.glb` and `heatmap.json` from `BL-005` `/api/cad/*` using Babylon.js (Apache 2.0) `@babylonjs/core` + `@babylonjs/loaders`.
- **FR-002**: Display Modes: **Shaded**, **Wireframe**, **X-Ray Neighbors**, and **Min-Distance Heatmap** with mm legend (Red `<= 0 mm`, Amber `< required`, Green/Blue safe).
- **FR-003**: Part Tree (`.ant-tree-*`) for all 6 in-scope parts with visibility toggle, isolate, and focus.
- **FR-004**: Witness-point 3D line markers connecting exact closest points `(p1, p2)` + clash-table click-to-focus camera.
- **FR-005**: Editable parameter sliders + scripted clash scenario shortcuts + **Run Clash Check** (`design_engineer` / `editable` mode only).
- **FR-006**: HITL Fix Suggestion controls (`Preview Fix`, `Accept Fix`, `Modify`, `Reject`).
- **FR-007**: Graceful WebGL fallback when WebGL context is unavailable (e.g., jsdom / headless devices) and clean `engine.dispose()` / `scene.dispose()` on unmount.
- **FR-008**: Embed inside all 3 role dashboards via `CarModelSlot.jsx` and expose `/cad-viewer` route in `App.jsx`.
