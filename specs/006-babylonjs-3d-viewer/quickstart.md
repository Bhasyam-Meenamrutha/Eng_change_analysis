# Quickstart Validation Guide: BL-006

## 1. Automated Tests & Production Build
```powershell
Push-Location frontend
npm test
npm run build
Pop-Location
```
Expected: All 6 test files (14/14 tests) pass cleanly; `vite build` emits `index`, `antd`, and lazy `babylon` chunks.

## 2. Manual Browser Validation
1. Start backend (`APP_ENV=dev`) and frontend (`npm run dev`).
2. Sign in as `design_engineer` → verify embedded 3D car viewer renders directly inside `/design-engineer/dashboard` with parameter sliders and **Load clash scenario...** selector.
3. Choose **Splitter → Splash Shield Clash** → confirm `CRITICAL` badge, red clash region, witness line, Pair Clearance table, and HITL fix suggestions (`Preview Fix`, `Accept`, `Modify`, `Reject`).
4. Toggle **Heatmap / Shaded / Wireframe / X-Ray**, test Eye/Isolate in the 6-part tree, click **Focus**, and click **Preview Fix** → verify `PASS` (`0.0 mm³`).
5. Click **3D CAD Viewer** in sidebar (`/cad-viewer`) → verify full-height view.
6. Sign in as `engineering_manager` and `chief_engineer` → verify viewer renders in read-only mode (no sliders or HITL Accept/Modify/Reject buttons).
