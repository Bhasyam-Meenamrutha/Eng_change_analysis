# Tasks: BL-006 (`006-babylonjs-3d-viewer`)
- [ ] T001 Install `@babylonjs/core` and `@babylonjs/loaders` in `frontend/package.json`
- [ ] T002 Create `frontend/src/services/cadApi.js`
- [ ] T003 Create `frontend/src/components/BabylonCadViewer.jsx` (with auth blob GLB fetch, 4 display modes, heatmap mm legend, witness lines, 6-part tree, clash table focus, sliders, HITL fix controls, WebGL fallback, clean disposal)
- [ ] T004 Update `frontend/src/components/CarModelSlot.jsx` to embed live `BabylonCadViewer` across all 3 role dashboards
- [ ] T005 Create `frontend/src/pages/CadViewerPage.jsx`, add `/cad-viewer` route in `frontend/src/App.jsx`, and add nav link in `frontend/src/layouts/AppShell.jsx`
- [ ] T006 Write `frontend/tests/BabylonCadViewer.test.jsx`
- [ ] T007 Run `npm test` and `npm run build`, verify clean build, mark all tasks `[X]`
