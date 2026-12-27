# Data Model & UI State: BL-006 (`BabylonCadViewer`)

## Component Props (`BabylonCadViewer`)

| Prop | Type | Default | Description |
| --- | --- | --- | --- |
| `initialPartId` | `string` | `"PART-FSP-003"` | Initial selected part (one of 6 parts) |
| `initialAnalysisId` | `string \| null` | `null` | Load an existing stored analysis instead of running baseline |
| `readOnly` | `boolean` | `false` | `true` for Roles 2 & 3 (hides parameter sliders, clash scenario dropdown, and HITL Accept/Modify/Reject) |
| `compact` | `boolean` | `false` | Compact height (`320px`) inside role dashboards vs `460px` on `/cad-viewer` |
| `onAnalysisChange` | `(result) => void` | optional | Notified whenever analysis loads/updates |
| `onFixDecision` | `({ analysis_id, suggestion_id, decision, parameter_changes }) => void` | optional | HITL callback (`accepted` \| `modify_requested` \| `rejected`) |

## Wrapper Props (`CarModelSlot`)

| Prop | Type | Default | Description |
| --- | --- | --- | --- |
| `mode` | `"editable" \| "readonly"` | `"readonly"` | Controls `readOnly={mode !== "editable"}` |
| `analysisId` | `string \| null` | `null` | Forwarded as `initialAnalysisId` |
| `partId` | `string` | `"PART-FSP-003"` | Forwarded as `initialPartId` |
| `onAnalysisChange`, `onFixDecision` | callbacks | optional | Forwarded directly to `BabylonCadViewer` |

## UI State
- `displayMode`: `"heatmap" | "shaded" | "wireframe" | "xray"`
- `hiddenParts`: `string[]` (toggled via Eye icon in 6-part tree)
- `isolatedPart`: `string | null` (toggled via Aim icon)
- `params`: `{ [paramName]: number }` (editable slider values)
- `analysis`: `ClashAnalysisResult | null`
- `heatmap`: `heatmap.json | null`
