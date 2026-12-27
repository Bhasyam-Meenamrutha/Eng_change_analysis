# Quickstart Validation Guide: BL-004

## 1. Automated Verification (Local Offline `APP_ENV=dev`)
```powershell
backend\.venv\Scripts\pytest.exe backend\tests -v
Push-Location frontend
npm test
npm run build
Pop-Location
```

## 2. Manual End-to-End Check
1. Start backend (`APP_ENV=dev`) and frontend (`npm run dev`).
2. Sign in as `design_engineer`, click **BOM & ECR Assistant** in the top header.
3. In **BOM & Docs Q&A**, ask *"Which Tier 1 & Tier 2 suppliers supply Front Splitter?"* → verify cited answer mentioning `Vortex Exterior Corp` & `Apex Polymer Resins`.
4. Switch to **ECR Edit Assistant**, ask *"Update Front Splitter extension from 45mm to 60mm and note clearance check"* → verify Before/After diff card appears with **Apply to Draft ECR** button.
5. Click **Apply to Draft ECR** → confirm a new versioned file appears in `ecr/` inside Document Library.
6. Sign in as `engineering_manager` and `chief_engineer` → verify both can open the chat drawer, query BOM/suppliers, and see **Copy** (NOT **Apply to Draft ECR**) on diff cards.
