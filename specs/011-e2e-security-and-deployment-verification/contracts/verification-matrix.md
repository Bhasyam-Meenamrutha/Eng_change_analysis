# Verification Matrix Contract (`BL-011`)

## 1. Automated Local / CI Verification Gates

| Gate ID | Check | Expected Result |
|---|---|---|
| `SEC-01` | Dynamic probe of all `/api/*` routes (excluding `/api/health`, `/api/auth/login`) unauthenticated | `401` on 100% of protected routes |
| `SEC-02` | Spoofed `Origin: https://evil.example.com` on mutating endpoints across all domains (`documents`, `chat`, `cad`, `ecrs`, `ccb`) | `403` on 100% |
| `SEC-03` | Cross-role matrix (Role 1 → Role 2/3, Role 2 → Role 1/3 decision writes, Role 3 → Role 1/2 draft/run writes) | `403` on 100% |
| `SEC-04` | RAG ACL isolation (Role 1/2/3 queries against restricted documents) | Zero restricted text/citation leakage |
| `SEC-05` | Path traversal (`..`, `/`, `\`, null byte), disallowed extension, oversized upload | `400`/`413`/`415` blocked cleanly |
| `SEC-06` | Compiled `frontend/dist/` & `.env.example` secret scan | Zero credentials, dev passwords, or private keys |
| `SEC-07` | Excluded phrase `"Coordinate with relevant department owners."` scan across repo & exported PDF/MD | `0` occurrences |
| `E2E-01` | Full 3-role journey on `PART-FSP-003` (`v1 -> v2 -> v3`, chat, 3D `.glb`, HITL fix, manager send-back, CCB edit, dual send-back, final approve/override, PDF + MD export under `reports/`) | All assertions pass |
| `DEP-01` | Static infra/CI contracts (`infra/cloud_run.tf`, `cloudbuild.yaml`, `cad_engine/cloudbuild.yaml`, Dockerfiles, `bigquery_audit.py`, `.gitignore`) | All pass |
| `AUD-01` | `npm audit` & `pip-audit` (or explicit unavailable note) | Reported verbatim in sign-off doc |

## 2. Live GCP / GitLab CI Verification Gates (`PENDING` until CloudOps rollout)

- `verify-cad-engine` (`_RUN_REPRO_CHECK=true`, 3x `--no-cache` determinism check)
- `infra:validate`, `infra:plan`, `infra:apply` (two-step `TF_VAR_frontend_origin`)
- `build-image` (backend + frontend pushed to Artifact Registry)
- `migrate-db` (`alembic upgrade heads` single head `0005_ccb_comments_and_decisions`)
- `add-username-password-accounts` (`tarun-accounts` Secret Manager seeding)
- Live Cloud Run smoke test across all 3 roles, `pgvector`, Vertex AI 768-dim embeddings, BigQuery `tarun_chat.messages` 6-col rows, GCS 6 managed folders, structured Cloud Logging (zero secrets), and `infra/storage_test.tf` cleanup status.
