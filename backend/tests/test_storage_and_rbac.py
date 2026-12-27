from pathlib import Path
from unittest.mock import MagicMock

import pytest
from fastapi.testclient import TestClient

from app.core.config import Settings
from app.main import create_app
from app.services.storage import GCSStorage, LocalDiskStorage, sanitize_filename


def _make_app(tmp_path: Path):
    db_file = tmp_path / "test.db"
    settings = Settings(
        _env_file=None,
        APP_ENV="dev",
        AUTH_ALLOWED_ORIGIN="http://localhost:5173",
        AUTH_SESSION_SECRET="storage-test-secret",
        DATABASE_URL=f"sqlite:///{db_file.as_posix()}",
        LOCAL_STORAGE_DIR=str(tmp_path / "storage"),
        MAX_UPLOAD_MB=1,
        MAX_CAD_UPLOAD_MB=2,
        DEV_USER_DESIGN_ENGINEER_USERNAME="design_engineer",
        DEV_USER_DESIGN_ENGINEER_PASSWORD="DesignPassword123!",
        DEV_USER_ENGINEERING_MANAGER_USERNAME="engineering_manager",
        DEV_USER_ENGINEERING_MANAGER_PASSWORD="ManagerPassword123!",
        DEV_USER_CHIEF_ENGINEER_USERNAME="chief_engineer",
        DEV_USER_CHIEF_ENGINEER_PASSWORD="ChiefPassword123!",
    )
    return create_app(settings=settings, seed_on_startup=False)


def _login(client: TestClient, username: str, password: str):
    res = client.post(
        "/api/auth/login",
        json={"username": username, "password": password},
        headers={"Origin": "http://localhost:5173"},
    )
    assert res.status_code == 200


def test_folder_rbac_matrix_upload_and_archive(tmp_path: Path):
    app = _make_app(tmp_path)
    with TestClient(app) as client:
        # Unauthenticated blocked
        r0 = client.post(
            "/api/documents/upload",
            data={"folder_prefix": "ecr"},
            files={"file": ("a.txt", b"hello", "text/plain")},
        )
        assert r0.status_code == 401

        # design_engineer: ecr/bom/cad/reference allowed; knowledge/reports denied
        _login(client, "design_engineer", "DesignPassword123!")
        for folder in ["ecr", "bom", "cad", "reference"]:
            if folder == "bom":
                data = (
                    "part_number,part_name,level,material,quantity,revision,unit_cost\n"
                    "P1,Part,0,ABS,1,A,10\n"
                ).encode()
                fname = f"{folder}.csv"
            else:
                data = f"content-{folder}".encode()
                fname = f"{folder}.txt"
            res = client.post(
                "/api/documents/upload",
                data={"folder_prefix": folder, "part_tags": "PART-FSP-003"},
                files={"file": (fname, data, "text/plain")},
            )
            assert res.status_code == 201, f"design_engineer failed on {folder}: {res.text}"

        for forbidden in ["knowledge", "reports"]:
            res = client.post(
                "/api/documents/upload",
                data={"folder_prefix": forbidden},
                files={"file": ("x.txt", b"data", "text/plain")},
            )
            assert res.status_code == 403

        # engineering_manager: reference/knowledge allowed; ecr/bom/cad/reports denied
        _login(client, "engineering_manager", "ManagerPassword123!")
        assert (
            client.post(
                "/api/documents/upload",
                data={"folder_prefix": "knowledge"},
                files={"file": ("mgr.txt", b"mgr-knowledge", "text/plain")},
            ).status_code
            == 201
        )
        for forbidden in ["ecr", "bom", "cad", "reports"]:
            assert (
                client.post(
                    "/api/documents/upload",
                    data={"folder_prefix": forbidden},
                    files={"file": ("no.txt", b"nope", "text/plain")},
                ).status_code
                == 403
            )

        # chief_engineer: knowledge allowed; others denied
        _login(client, "chief_engineer", "ChiefPassword123!")
        assert (
            client.post(
                "/api/documents/upload",
                data={"folder_prefix": "knowledge"},
                files={"file": ("ccb.txt", b"ccb-policy", "text/plain")},
            ).status_code
            == 201
        )
        for forbidden in ["ecr", "bom", "cad", "reference", "reports"]:
            assert (
                client.post(
                    "/api/documents/upload",
                    data={"folder_prefix": forbidden},
                    files={"file": ("no.txt", b"nope", "text/plain")},
                ).status_code
                == 403
            )


def test_dedup_versioning_download_archive_and_validation(tmp_path: Path):
    app = _make_app(tmp_path)
    with TestClient(app) as client:
        _login(client, "design_engineer", "DesignPassword123!")

        # Path traversal & invalid part tag & bad ext & empty & oversize
        assert (
            client.post(
                "/api/documents/upload",
                data={"folder_prefix": "ecr"},
                files={"file": ("../evil.txt", b"x", "text/plain")},
            ).status_code
            == 400
        )
        assert (
            client.post(
                "/api/documents/upload",
                data={"folder_prefix": "ecr", "part_tags": "INVALID-PART"},
                files={"file": ("ok.txt", b"x", "text/plain")},
            ).status_code
            == 400
        )
        assert (
            client.post(
                "/api/documents/upload",
                data={"folder_prefix": "ecr"},
                files={"file": ("virus.exe", b"x", "application/octet-stream")},
            ).status_code
            == 415
        )
        assert (
            client.post(
                "/api/documents/upload",
                data={"folder_prefix": "ecr"},
                files={"file": ("empty.txt", b"", "text/plain")},
            ).status_code
            == 400
        )
        assert (
            client.post(
                "/api/documents/upload",
                data={"folder_prefix": "ecr"},
                files={"file": ("big.txt", b"a" * (1024 * 1024 + 10), "text/plain")},
            ).status_code
            == 413
        )

        # First upload -> v1
        r1 = client.post(
            "/api/documents/upload",
            data={"folder_prefix": "ecr", "part_tags": "PART-FSP-003"},
            files={"file": ("ecr_doc.md", b"# Rev 1", "text/markdown")},
        )
        assert r1.status_code == 201
        assert r1.json()["duplicate"] is False
        assert r1.json()["document"]["version"] == 1
        doc_id = r1.json()["document"]["id"]

        # Exact same content -> duplicate: true (200)
        r_dup = client.post(
            "/api/documents/upload",
            data={"folder_prefix": "ecr", "part_tags": "PART-FSP-003"},
            files={"file": ("ecr_doc.md", b"# Rev 1", "text/markdown")},
        )
        assert r_dup.status_code == 200
        assert r_dup.json()["duplicate"] is True
        assert r_dup.json()["document"]["id"] == doc_id

        # Modified content same filename -> v2 (201)
        r_v2 = client.post(
            "/api/documents/upload",
            data={"folder_prefix": "ecr", "part_tags": "PART-FSP-003"},
            files={"file": ("ecr_doc.md", b"# Rev 2 updated", "text/markdown")},
        )
        assert r_v2.status_code == 201
        assert r_v2.json()["document"]["version"] == 2

        # Download v2 works
        dl = client.get(f"/api/documents/{r_v2.json()['document']['id']}/download")
        assert dl.status_code == 200
        assert dl.content == b"# Rev 2 updated"

        # Soft-delete blocked for engineering_manager on ecr/
        _login(client, "engineering_manager", "ManagerPassword123!")
        assert client.delete(f"/api/documents/{doc_id}").status_code == 403

        # Allowed for design_engineer on ecr/
        _login(client, "design_engineer", "DesignPassword123!")
        assert client.delete(f"/api/documents/{doc_id}").status_code == 200
        assert client.get(f"/api/documents/{doc_id}/download").status_code == 404


def test_local_and_mocked_gcs_storage_adapters(tmp_path: Path):
    local = LocalDiskStorage(str(tmp_path / "local"))
    uri = local.put_bytes("ecr/id1/test.txt", b"abc", "text/plain")
    assert uri == "local://ecr/id1/test.txt"
    assert local.exists("ecr/id1/test.txt")
    assert local.get_bytes("ecr/id1/test.txt") == b"abc"

    mock_blob = MagicMock()
    mock_blob.download_as_bytes.return_value = b"cloud-data"
    mock_blob.exists.return_value = True
    mock_bucket = MagicMock()
    mock_bucket.blob.return_value = mock_blob
    mock_client = MagicMock()
    mock_client.bucket.return_value = mock_bucket

    gcs = GCSStorage("my-bucket", client=mock_client)
    assert gcs.put_bytes("bom/id2/bom.csv", b"1,2", "text/csv") == "gs://my-bucket/bom/id2/bom.csv"
    assert gcs.get_bytes("bom/id2/bom.csv") == b"cloud-data"
    assert gcs.exists("bom/id2/bom.csv") is True

    with pytest.raises(Exception):
        sanitize_filename("../../secret.env")
