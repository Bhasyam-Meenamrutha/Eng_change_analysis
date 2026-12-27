import re
from pathlib import Path

from fastapi.routing import APIRoute
from fastapi.testclient import TestClient

from app.core.config import Settings
from app.main import create_app

REPO_ROOT = Path(__file__).resolve().parents[3]
EXCLUDED_PHRASE = "coordinate with relevant department owners"
PUBLIC_AUTH_EXEMPT = {
    ("GET", "/api/health"),
    ("POST", "/api/auth/login"),
    # Idempotent cookie-clearing route (still enforces Origin validation).
    ("POST", "/api/auth/logout"),
}


def _make_app(tmp_path: Path):
    settings = Settings(
        _env_file=None,
        APP_ENV="dev",
        AUTH_ALLOWED_ORIGIN="http://localhost:5173",
        AUTH_SESSION_SECRET="bl011-security-test-secret",
        DATABASE_URL=f"sqlite:///{(tmp_path / 'sec.db').as_posix()}",
        LOCAL_STORAGE_DIR=str(tmp_path / "storage"),
        DEV_USER_DESIGN_ENGINEER_USERNAME="design_engineer",
        DEV_USER_DESIGN_ENGINEER_PASSWORD="DesignPassword123!",
        DEV_USER_ENGINEERING_MANAGER_USERNAME="engineering_manager",
        DEV_USER_ENGINEERING_MANAGER_PASSWORD="ManagerPassword123!",
        DEV_USER_CHIEF_ENGINEER_USERNAME="chief_engineer",
        DEV_USER_CHIEF_ENGINEER_PASSWORD="ChiefPassword123!",
    )
    return create_app(settings=settings, seed_on_startup=True)


def _login(client: TestClient, username: str, password: str):
    res = client.post("/api/auth/login", json={"username": username, "password": password})
    assert res.status_code == 200


def _fill_path_params(path: str) -> str:
    return re.sub(r"\{[^}]+\}", "nonexistent-id", path)


def test_sec01_dynamic_unauthenticated_probe_returns_401(tmp_path: Path):
    app = _make_app(tmp_path)
    checked = 0
    schema = app.openapi()
    with TestClient(app) as client:
        for path, ops in schema.get("paths", {}).items():
            if not path.startswith("/api/"):
                continue
            target = _fill_path_params(path)
            for method in sorted(ops.keys()):
                m = method.upper()
                if m in {"HEAD", "OPTIONS"}:
                    continue
                if (m, path) in PUBLIC_AUTH_EXEMPT:
                    continue
                res = client.request(m, target)
                assert res.status_code == 401, (
                    f"SEC-01 FAILED: {m} {path} returned {res.status_code} unauthenticated"
                )
                checked += 1
    assert checked >= 15, f"Expected broad API coverage, only checked {checked} routes"


def test_sec02_spoofed_origin_rejected_across_all_domains(tmp_path: Path):
    app = _make_app(tmp_path)
    evil = {"Origin": "https://attacker.example.com"}
    with TestClient(app) as client:
        _login(client, "design_engineer", "DesignPassword123!")
        assert client.post("/api/ecrs", json={"title": "Illegal Origin"}, headers=evil).status_code == 403
        assert client.post("/api/chat/messages", json={"message": "hi"}, headers=evil).status_code == 403
        assert client.post("/api/cad/analyze", json={"part_id": "PART-FSP-003"}, headers=evil).status_code == 403
        assert client.post("/api/auth/logout", headers=evil).status_code == 403

        _login(client, "chief_engineer", "ChiefPassword123!")
        assert (
            client.post(
                "/api/ccb/ecrs/any-id/comments",
                json={"comment": "evil"},
                headers=evil,
            ).status_code
            == 403
        )
        assert (
            client.post(
                "/api/ccb/ecrs/any-id/decision",
                json={"decision": "APPROVE"},
                headers=evil,
            ).status_code
            == 403
        )
        assert (
            client.post(
                "/api/ccb/ecrs/any-id/report?format=pdf",
                headers=evil,
            ).status_code
            == 403
        )


def test_sec03_cross_role_rbac_matrix(tmp_path: Path):
    app = _make_app(tmp_path)
    with TestClient(app) as client:
        _login(client, "design_engineer", "DesignPassword123!")
        ecr_id = client.post(
            "/api/ecrs",
            json={"title": "RBAC Matrix Target", "part_id": "PART-FSP-003"},
        ).json()["id"]

        # Role 1 cannot run Role 2 or Role 3 actions
        assert client.post(f"/api/ecrs/{ecr_id}/run-role2").status_code == 403
        assert client.post(f"/api/ecrs/{ecr_id}/manager-comments", json={"comment": "x"}).status_code == 403
        assert client.post(f"/api/ecrs/{ecr_id}/submit-to-ccb", json={}).status_code == 403
        assert client.get("/api/ccb/queue").status_code == 403
        assert client.get(f"/api/ccb/ecrs/{ecr_id}").status_code == 403
        assert client.post(f"/api/ccb/ecrs/{ecr_id}/comments", json={"comment": "x"}).status_code == 403
        assert client.post(f"/api/ccb/ecrs/{ecr_id}/decision", json={"decision": "APPROVE"}).status_code == 403
        assert client.post(f"/api/ccb/ecrs/{ecr_id}/report?format=pdf").status_code == 403
        assert client.get(f"/api/ccb/ecrs/{ecr_id}/report/latest?format=pdf").status_code == 403

        # Role 2 cannot run Role 1 or Role 3 review/decision writes
        _login(client, "engineering_manager", "ManagerPassword123!")
        assert client.post("/api/ecrs", json={"title": "Illegal"}).status_code == 403
        assert client.post(f"/api/ecrs/{ecr_id}/run-role1").status_code == 403
        assert client.post(f"/api/ecrs/{ecr_id}/submit-to-manager", json={}).status_code == 403
        assert client.get("/api/ccb/queue").status_code == 403
        assert client.post(f"/api/ccb/ecrs/{ecr_id}/comments", json={"comment": "x"}).status_code == 403
        assert client.post(f"/api/ccb/ecrs/{ecr_id}/decision", json={"decision": "APPROVE"}).status_code == 403

        # Role 3 cannot run Role 1 or Role 2 draft/agent writes
        _login(client, "chief_engineer", "ChiefPassword123!")
        assert client.post("/api/ecrs", json={"title": "Illegal"}).status_code == 403
        assert client.post(f"/api/ecrs/{ecr_id}/run-role1").status_code == 403
        assert client.post(f"/api/ecrs/{ecr_id}/run-role2").status_code == 403
        assert client.post(f"/api/ecrs/{ecr_id}/submit-to-ccb", json={}).status_code == 403


def test_sec04_rag_acl_prevents_restricted_leakage(tmp_path: Path):
    app = _make_app(tmp_path)
    with TestClient(app) as client:
        _login(client, "chief_engineer", "ChiefPassword123!")
        secret_marker = "CONFIDENTIAL_EXECUTIVE_MARGIN_99441"
        up = client.post(
            "/api/documents/upload",
            data={"folder_prefix": "knowledge"},
            files={
                "file": (
                    "exec_restricted.txt",
                    f"Executive note {secret_marker} for board review.".encode("utf-8"),
                    "text/plain",
                )
            },
        )
        assert up.status_code in {200, 201}
        doc_id = up.json()["document"]["id"]

        # Restrict document strictly to chief_engineer inside DB metadata for ACL proof
        with app.state.db_session_factory() as db:
            from app.models.chunk import DocumentChunk
            from app.models.document import Document

            doc = db.get(Document, doc_id)
            doc.allowed_roles = ["chief_engineer"]
            for ch in db.query(DocumentChunk).filter(DocumentChunk.document_id == doc_id).all():
                ch.allowed_roles = ["chief_engineer"]
            db.commit()

        # Role 1 query must never receive restricted marker or filename
        _login(client, "design_engineer", "DesignPassword123!")
        ans = client.post(
            "/api/chat/messages",
            json={"message": f"Tell me about {secret_marker}"},
        )
        assert ans.status_code == 200
        body = str(ans.json())
        assert secret_marker not in body
        assert "exec_restricted.txt" not in body


def test_sec05_traversal_mime_and_oversized_upload_blocked(tmp_path: Path):
    app = _make_app(tmp_path)
    with TestClient(app) as client:
        _login(client, "design_engineer", "DesignPassword123!")

        # Path traversal filename
        trav = client.post(
            "/api/documents/upload",
            data={"folder_prefix": "ecr"},
            files={"file": ("../../etc/passwd.txt", b"bad", "text/plain")},
        )
        assert trav.status_code in {400, 422}

        # Disallowed extension (.exe)
        bad_ext = client.post(
            "/api/documents/upload",
            data={"folder_prefix": "ecr"},
            files={"file": ("payload.exe", b"MZ", "application/octet-stream")},
        )
        assert bad_ext.status_code == 415

        # Traversal download key on CAD asset endpoint
        cad_trav = client.get("/api/cad/analyses/sample/assets/..%2F..%2Fsecret.txt")
        assert cad_trav.status_code in {400, 404, 422}

        # Unauthorized managed folder write (`reports/` blocked manually)
        rep_block = client.post(
            "/api/documents/upload",
            data={"folder_prefix": "reports"},
            files={"file": ("fake.pdf", b"%PDF-1.4", "application/pdf")},
        )
        assert rep_block.status_code == 403


def test_sec06_bundle_and_template_secret_hygiene():
    patterns = [
        ("PRIVATE_KEY_HEADER", re.compile(r"BEGIN (?:RSA |EC |OPENSSH )?PRIVATE KEY")),
        ("GOOGLE_API_KEY", re.compile(r"AIza[0-9A-Za-z_-]{35}")),
        ("SA_JSON_KEY", re.compile(r'"private_key_id"\s*:')),
    ]

    # Check .env.example never contains real password values
    env_example = (REPO_ROOT / ".env.example").read_text(encoding="utf-8")
    for label, rx in patterns:
        assert not rx.search(env_example), f"SEC-06 FAILED: {label} found in .env.example"

    # Load local .env secrets ONLY as comparison needles (never echoed on failure!)
    secret_needles = []
    env_file = REPO_ROOT / ".env"
    if env_file.exists():
        for line in env_file.read_text(encoding="utf-8").splitlines():
            if "=" in line and not line.strip().startswith("#"):
                k, v = line.split("=", 1)
                k = k.strip()
                v = v.strip().strip('"').strip("'")
                if (
                    ("PASSWORD" in k or "SESSION_SECRET" in k)
                    and len(v) >= 8
                    and "change_me" not in v.lower()
                ):
                    secret_needles.append((k, v))

    dist_dir = REPO_ROOT / "frontend" / "dist"
    if dist_dir.exists():
        for path in dist_dir.rglob("*"):
            if not path.is_file() or path.suffix.lower() not in {".js", ".css", ".html", ".json"}:
                continue
            text = path.read_text(encoding="utf-8", errors="ignore")
            for label, rx in patterns:
                assert not rx.search(text), f"SEC-06 FAILED: {label} found in {path.name}"
            for key_name, val in secret_needles:
                assert val not in text, (
                    f"SEC-06 FAILED: value of env key '{key_name}' leaked into {path.name}"
                )


def test_sec07_excluded_phrase_absent_across_app_sources():
    scan_roots = [
        REPO_ROOT / "backend" / "app",
        REPO_ROOT / "backend" / "seed",
        REPO_ROOT / "frontend" / "src",
    ]
    exts = {".py", ".js", ".jsx", ".ts", ".tsx", ".json", ".md", ".txt", ".csv"}
    offenders = []
    for root in scan_roots:
        if not root.exists():
            continue
        for path in root.rglob("*"):
            if not path.is_file() or path.suffix.lower() not in exts:
                continue
            if EXCLUDED_PHRASE in path.read_text(encoding="utf-8", errors="ignore").lower():
                offenders.append(str(path.relative_to(REPO_ROOT)))
    assert not offenders, f"SEC-07 FAILED: excluded phrase found in {offenders}"
