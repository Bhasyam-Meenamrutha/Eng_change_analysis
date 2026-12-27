# infra/

Terraform for the team's Google Cloud project. CI plans and applies it on MARS; nobody applies it from a laptop.

## How a change reaches Google Cloud

1. Change `.tf` files on a branch. Before pushing, run `terraform fmt -recursive` and `terraform validate` in `infra/`
   (CI fails on unformatted files).
2. Open a merge request. Its pipeline runs `preflight` → `infra:validate` → `infra:plan`; read the plan in the
   `infra:plan` job log. Apply never runs on a merge request.
3. Merge to `main`. The pipeline on `main` plans again.
4. If the plan is what you expect, start `infra:apply` by hand (CI/CD → Pipelines → the pipeline → play button).

If an apply fails part-way, run the pipeline again for a fresh plan; don't retry the old apply job (its plan is stale).

## Private Cloud SQL and product storage

The Terraform configuration prepares a PostgreSQL 16 instance and `ford_forge` database with private IP only,
backups and point-in-time recovery. It references the existing Shared VPC network in `var.network_project_id`
(default `cloud-admin-sbx`) and subnet `miraclesoft-gcp-sbx002-mss-ford-forge-001-us-central1` (see
`infra/cloud_sql.tf` and `infra/variables.tf`). Cloud Run uses private-range egress. Cloud SQL, its database,
and any newly created PSA resources have deletion protection (`prevent_destroy = true`) in Terraform.

Before planning, coordinate with CloudOps and configure these persistent CI/CD variables:

| Variable | Required value |
|---|---|
| `TF_VAR_network_name` | Existing VPC name in `TF_VAR_project_id`. |
| `TF_VAR_create_psa_connection` | `true` only if there is no existing Service Networking connection and CloudOps approves a new one; otherwise `false`. |
| `TF_VAR_psa_cidr` | Only for a new connection: approved canonical IPv4 CIDR of `/24` or larger, separate from the subnet and all other networks/routes. Omit for an existing connection. |
| `TF_VAR_database_tier` | Approved Cloud SQL PostgreSQL tier. |
| `TF_VAR_product_bucket_name` | Existing product-data bucket name, with uniform bucket-level access. Do not use the build or onboarding bucket. |
| `TF_VAR_postgres_password` | Sensitive password for the Cloud SQL `postgres` user; mark this CI variable masked. |
| `TF_VAR_postgres_password_version` | Do not add for the initial deployment; Terraform defaults to `1`. Add later only when rotating the password and increment the value. |
| `TF_VAR_frontend_origin` | Optional for the first deployment only. Terraform uses a temporary valid HTTPS placeholder so both services can be created. After creation, set it to the exact `frontend_service_url` and apply again. |

Confirm the `/26` is available in the VPC before applying. PSA is a separate allocated range, not a subnet. If a
Service Networking connection already exists, CloudOps must confirm it has sufficient free capacity; do not create
a second connection. This configuration requires the VPC to be in the project identified by `TF_VAR_project_id`;
it does not configure a Shared VPC hosted in another project. The project needs the relevant Cloud SQL Admin,
Compute, Service Networking, Cloud Run, and Cloud Storage APIs and permissions enabled by CloudOps. Creating a
subnet, PSA range, or connection may require network administration permissions beyond the normal CI role.
Do not change or delete an existing PSA connection: other services may depend on it.

The existing bucket receives managed folders `ecr/`, `bom/`, `cad/`, `reference/`, `knowledge/`, and `reports/`;
no existing objects are deleted. Import any of those managed folders that already exist before applying. Terraform
grants the current Cloud Run identity `roles/storage.objectUser` on the entire bucket, so backend authorization and
RAG filtering must enforce the backlog's role restrictions. Confirm the CI identity can manage bucket IAM and
managed folders. The bucket itself is not created or deleted.

The backend receives `APP_ENV=development`, `DB_HOST`, `DB_PORT`, `DB_NAME`, `DB_USER`, `DB_PASSWORD`,
`AUTH_ACCOUNT_SECRET_VERSION`, `AUTH_SESSION_SECRET` (from `${var.prefix}-session-key` secret `latest`), and
`AUTH_ALLOWED_ORIGIN`. Ensure `${var.prefix}-session-key` has an enabled random secret version before deploying.
The frontend receives `BACKEND_ORIGIN`, while `VITE_API_BASE_URL=/api` is embedded by its production image.
Before using the database, enable `pgvector` using the `engineering-change-analysis-migrate` job
(`alembic upgrade heads`, starting with `0001_enable_pgvector`).

### Known CloudOps Follow-Up Notes (BL-002 Drift Check)
- **Subnet & Shared VPC:** `infra/cloud_sql.tf` references subnet `miraclesoft-gcp-sbx002-mss-ford-forge-001-us-central1` in `var.network_project_id` (`cloud-admin-sbx`). Do not rename or alter it without CloudOps approval.
- **`DB_PASSWORD` hardening (optional):** Currently passed from sensitive `TF_VAR_postgres_password` in `infra/cloud_run.tf`; evaluate migrating to a Secret Manager `secret_key_ref` with CloudOps approval.
- **Temporary smoke bucket:** Remove `infra/storage_test.tf` in a dedicated MR once onboarding bucket verification is confirmed complete.

Application services use `var.application_name`, which defaults to
`engineering-change-analysis`: `engineering-change-analysis-frontend` and
`engineering-change-analysis-backend`. The existing `var.prefix` remains for
stateful infrastructure names so this naming change does not recreate Cloud SQL,
service accounts, buckets, or secrets.

For a greenfield Cloud Run deployment, run the first plan/apply without
`TF_VAR_frontend_origin`. Both services are created with a temporary backend
origin value. Read the `frontend_service_url` output, set
`TF_VAR_frontend_origin` to that exact HTTPS URL, and run plan/apply again before
testing login. Health and static application deployment can run before that
second apply, but state-changing authenticated requests must not be considered
ready until the exact origin is configured.

Review the full plan for unexpected changes, including to the existing Cloud Run service and bucket IAM. Terraform
does not check the new PSA CIDR against other subnets, routes, or allocations. Do not apply until CloudOps verifies
these dependencies and grants access. Creating Cloud SQL and networking resources incurs charges.

## BL-010 account secret

Terraform creates `${var.prefix}-accounts` and grants the backend runtime access.
This is the sole application sign-in source. It contains usernames, Argon2id
password hashes, and assigned roles; Google OAuth and email checks are not used.

Before testing sign-in, add an enabled version with this shape:

```json
{"accounts":[{"username":"<username>","password_hash":"<Argon2id hash>","role":"<approved role>"}]}
```

The manual `add-username-password-accounts` CI job accepts the masked
`AUTH_USERNAME_PASSWORD_SECRET_JSON` payload and adds it as a new version.
Do not expose or log that variable.

The jobs come from the CloudOps catalog component `gcp-reusable-flows/terraform-plan-apply`, pinned in
`.gitlab-ci.yml`. CI signs in to Google Cloud through Workload Identity Federation as the repo's CI service account;
there are no keys. That account can only manage the team's own project and its own prefix in the state bucket.

## Files

| File | What it holds |
|------|---------------|
| `backend.tf` | GCS state backend; bucket and prefix come from CI variables |
| `providers.tf` | Terraform and Google provider versions; the project is its own quota project |
| `variables.tf` | `project_id` (from the `TF_VAR_project_id` CI variable) and `region` |
| `cloud_sql.tf` | Private Cloud SQL, subnet, and optional new PSA connection |
| `product_storage.tf` | Managed folders and runtime access in the existing product-data bucket |
| `cloud_run.tf` | Separate frontend and backend Cloud Run services |
| `backend_app.tf` | Account secret, runtime IAM, and application resources |
| `storage_test.tf` | Temporary onboarding smoke test: one Cloud Storage bucket. Remove once proven |
| `outputs.tf` | Outputs shown at the end of apply |

## One-time setup per repo (organizers and CloudOps)

1. CloudOps onboards the repo: GCP project, CI service account, Workload Identity provider for this repo's exact path,
   state prefix, enabled APIs.
2. Turn on CI/CD for the project (Settings → General → Visibility, project features, permissions → CI/CD).
3. Add the project CI/CD variables (Settings → CI/CD → Variables): `WIF_PROVIDER`, `WIF_AUDIENCE`, `PLATFORM_CI_SA`,
   `TF_VAR_project_id`, `TF_STATE_BUCKET`, `TF_STATE_PREFIX`. The `preflight` job fails and names any that are missing.
4. Merge to `main`, run `infra:apply` and check that the bucket `<project_id>-onboarding-smoke-test` exists
   (Cloud Storage → Buckets). Then delete `storage_test.tf` in a second merge request and apply again: that proves the
   delete path and leaves `infra/` empty for the team.

## What the CI service account can use

Cloud Run, BigQuery, Cloud Storage, Vertex AI, Cloud Scheduler, Filestore, Cloud SQL, Cloud Build, Secret Manager and
Pub/Sub, plus Artifact Registry (images) and creating the app's own runtime service accounts. To deploy something that
runs as one of those accounts (Cloud Run, Scheduler, Build, Vertex AI), grant the CI account roles/iam.serviceAccountUser
on that runtime account in Terraform (google_service_account_iam_member); it has no project-wide actAs.
It can give those accounts project-level roles only from a fixed list (run.invoker, bigquery.dataEditor,
storage.objectUser, aiplatform.user, cloudsql.client, secretmanager.secretAccessor, pubsub.publisher/subscriber,
logging.logWriter, ...); any other role is rejected. Prefer granting on the resource itself (a bucket, a secret, a
topic) where you can. Anything else (load balancers, other roles, ...) needs a request to CloudOps first.

## Rules

- The CI service account cannot enable APIs. If Terraform fails with "API has not been used in project … or it is
  disabled", ask CloudOps to enable it; don't work around it.
- Never commit state, plan files, keys or `*.tfvars` with real values.
 j