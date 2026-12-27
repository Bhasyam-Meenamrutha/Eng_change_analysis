# Phase 0 Research & Decisions: BL-002

## 1. Frontend Nginx Unprivileged Proxy & Cloud Run HTTPS SNI
- **Decision**: Use `nginxinc/nginx-unprivileged:1.27-alpine` with `/etc/nginx/templates/default.conf.template` and `NGINX_ENVSUBST_FILTER=BACKEND_ORIGIN`.
- **Rationale**:
  - Runs as non-root `nginx` user natively on port `8080` (matching Cloud Run `container_port = 8080`).
  - Official nginx image automatically runs `envsubst` on `/etc/nginx/templates/*.template` at container start and strips nothing from `$host`, `$remote_addr`, or `$uri` when `NGINX_ENVSUBST_FILTER=BACKEND_ORIGIN` is set!
  - Setting `proxy_ssl_server_name on;` and `proxy_set_header Host $proxy_host;` is **mandatory** for proxying to Cloud Run `https://*.run.app` origins (otherwise TLS SNI fails with 404/502).
  - Forward `Cookie`, `Origin`, `Referer`, `X-Forwarded-For`, and `X-Forwarded-Proto` so FastAPI session auth and `Origin` CSRF checks work identically through the proxy.
- **Alternatives considered**: Root `nginx:alpine` (rejected — violates non-root least-privilege goal); hardcoded origin in nginx config (rejected — Cloud Run URL is unknown at image build time).

## 2. Backend Container & Alembic Entrypoint
- **Decision**: `python:3.12-slim` with non-root user `appuser`, `WORKDIR /app`, `requirements.txt` installed system-wide, `COPY backend/ /app/`, `EXPOSE 8080`, default `CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8080"]`.
- **Rationale**: Because `infra/cloud_run.tf` overrides command/args on the migrate job (`command = ["alembic"]`, `args = ["upgrade", "heads"]`), placing `alembic.ini` and `alembic/` directly in `/app` guarantees `alembic upgrade heads` works immediately with zero path tweaks.
- **Alternatives considered**: Separate migration Dockerfile (rejected — `.gitlab-ci.yml` deploys the exact same `var.backend_image` to both service and migration job).

## 3. PostgreSQL Driver (`psycopg[binary]`)
- **Decision**: Use `psycopg[binary]>=3.2.0,<4.0.0` (psycopg v3) with SQLAlchemy URL scheme `postgresql+psycopg://`.
- **Rationale**: Ships prebuilt manylinux wheels for Python 3.12 (`libpq` bundled), avoids needing `gcc`/`libpq-dev` in `python:3.12-slim`, and supports `pgvector` natively in Wave 2.
- **Alternatives considered**: `psycopg2-binary` (legacy v2 driver).

## 4. `AUTH_SESSION_SECRET` Binding on Cloud Run
- **Decision**: Reference the **already-provisioned** `google_secret_manager_secret.session` (`tarun-session-key`, version `latest`) in `infra/cloud_run.tf` using `value_source { secret_key_ref { secret = ...; version = "latest" } }`, plus add `google_secret_manager_secret_iam_member.session_accessor` to `depends_on` on `google_cloud_run_v2_service.backend`.
- **Rationale**: `infra/backend_app.tf` already creates `tarun-session-key` and grants `roles/secretmanager.secretAccessor` to `tarun-run`, so zero new Terraform resources or IAM grants are needed — and `APP_ENV=development` won't crash on startup!
- **Note**: Before running the cloud app, an operator must add an enabled version to `tarun-session-key` (documented in `docs/DEPLOYMENT.md` & `infra/README.md`).

## 5. `infra/` Drift Reconciliation Approach
- **Decision**: Leave `infra/cloud_sql.tf` and `infra/variables.tf` resource names/defaults **untouched** (all stateful resources have `prevent_destroy = true`), update `infra/README.md` to match the real code (`miraclesoft-gcp-sbx002-mss-ford-forge-001-us-central1` subnet, Shared VPC host project `cloud-admin-sbx`), document `DB_PASSWORD` Secret Manager migration option and `infra/storage_test.tf` removal plan.
- **Rationale**: Updating documentation matches actual live infra safely with zero risk of destroying Cloud SQL or networking.
