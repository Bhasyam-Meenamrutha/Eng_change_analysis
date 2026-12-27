# Phase 0 Research & Decisions: BL-006 (`006-babylonjs-3d-viewer`)

## 1. Authenticated GLB Fetching for Babylon.js
- **Decision**: Fetch `.glb` via `fetch(url, { credentials: "include" })` → `blob()` → `URL.createObjectURL(blob)` → `SceneLoader.AppendAsync("", blobUrl, scene, null, ".glb")`, revoking the Blob URL on reload and unmount.
- **Rationale**: Ensures our `HttpOnly` session cookie always accompanies the asset request (avoiding 401 failures from XHR loaders) and prevents memory leaks.

## 2. Coordinate System Alignment
- **Decision**: Convert witness points `(x, y, z)` mm → `(x * 0.001, z * 0.001, y * 0.001)` meters to match `cad_engine/exporter.py` verbatim.

## 3. Bundle Size Optimization
- **Decision**: Dynamically import `@babylonjs/core` & `@babylonjs/loaders/glTF` inside `loadAnalysisAssets` and configure Vite `manualChunks` (`babylon`, `antd`) so the main entry bundle stays small (`~77 kB`).

## 4. WebGL Availability & Clean Disposal
- **Decision**: Probe `webgl2`/`webgl` context before creating `Engine`; display a clean fallback banner when unavailable (e.g., jsdom / headless devices), and always call `engine.dispose()` + remove resize listeners on unmount.
