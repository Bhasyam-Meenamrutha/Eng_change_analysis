from pathlib import Path

from fastapi.testclient import TestClient

from app.core.config import Settings
from app.main import create_app


def _make_app(tmp_path: Path):
    settings = Settings(
        _env_file=None,
        APP_ENV="dev",
        AUTH_ALLOWED_ORIGIN="http://localhost:5173",
        AUTH_SESSION_SECRET="cad-test-secret",
        DATABASE_URL=f"sqlite:///{(tmp_path / 'cad.db').as_posix()}",
        LOCAL_STORAGE_DIR=str(tmp_path / "storage"),
        DEV_USER_DESIGN_ENGINEER_USERNAME="design_engineer",
        DEV_USER_DESIGN_ENGINEER_PASSWORD="DesignPassword123!",
    )
    return create_app(settings=settings, seed_on_startup=False)


def test_cad_api_auth_validation_clash_glb_and_apply_fix(tmp_path: Path):
    app = _make_app(tmp_path)
    with TestClient(app) as client:
        # Unauthenticated rejected
        assert client.get("/api/cad/parts").status_code == 401
        assert client.post("/api/cad/analyze", json={"part_id": "PART-FSP-003"}).status_code == 401

        client.post(
            "/api/auth/login",
            json={"username": "design_engineer", "password": "DesignPassword123!"},
        )

        # Bad Origin rejected
        assert (
            client.post(
                "/api/cad/analyze",
                json={"part_id": "PART-FSP-003"},
                headers={"Origin": "https://evil.example"},
            ).status_code
            == 403
        )

        # 6 parts listed
        parts_res = client.get("/api/cad/parts")
        assert parts_res.status_code == 200
        assert len(parts_res.json()["parts"]) == 6

        # Unknown part & out-of-bounds parameter
        assert client.post("/api/cad/analyze", json={"part_id": "PART-FAKE-999"}).status_code == 404
        assert (
            client.post(
                "/api/cad/analyze",
                json={"part_id": "PART-FSP-003", "parameters": {"rear_extension_mm": 999}},
            ).status_code
            == 422
        )

        # Run clash scenario (Front Splitter into Splash Shield)
        res = client.post(
            "/api/cad/analyze",
            json={
                "part_id": "PART-FSP-003",
                "parameters": {"front_extension_mm": 60, "rear_extension_mm": 25},
                "include_fix_suggestions": True,
            },
        )
        assert res.status_code == 200
        body = res.json()
        assert body["overall_status"] == "CRITICAL"
        assert body["max_clash_volume_mm3"] > 0
        assert len(body["fix_suggestions"]) >= 1
        aid = body["analysis_id"]

        # Stream GLB + heatmap + path traversal block
        glb = client.get(f"/api/cad/analyses/{aid}/assets/assembly.glb")
        assert glb.status_code == 200
        assert glb.headers["content-type"] == "model/gltf-binary"
        assert glb.content[:4] == b"glTF"

        hm = client.get(f"/api/cad/analyses/{aid}/assets/heatmap.json")
        assert hm.status_code == 200

        assert client.get(f"/api/cad/analyses/{aid}/assets/..%2Fsecret").status_code in (400, 404)
        assert client.get(f"/api/cad/analyses/{aid}/assets/evil.exe").status_code == 404

        # Apply top fix -> PASS with 0 clash volume
        sug_id = body["fix_suggestions"][0]["suggestion_id"]
        fixed = client.post(
            f"/api/cad/analyses/{aid}/apply-fix",
            json={"suggestion_id": sug_id},
        )
        assert fixed.status_code == 200
        assert fixed.json()["overall_status"] == "PASS"
        assert fixed.json()["max_clash_volume_mm3"] == 0.0
