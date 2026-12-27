import io
from pathlib import Path

from fastapi.testclient import TestClient
from openpyxl import Workbook

from app.core.config import Settings
from app.main import create_app
from app.services.doc_extractor import extract_text
from app.services.document_hooks import register_document_uploaded_listener


def _make_seeded_app(tmp_path: Path):
    db_file = tmp_path / "seeded.db"
    settings = Settings(
        _env_file=None,
        APP_ENV="dev",
        AUTH_ALLOWED_ORIGIN="http://localhost:5173",
        AUTH_SESSION_SECRET="bom-test-secret",
        DATABASE_URL=f"sqlite:///{db_file.as_posix()}",
        LOCAL_STORAGE_DIR=str(tmp_path / "storage"),
        DEV_USER_DESIGN_ENGINEER_USERNAME="design_engineer",
        DEV_USER_DESIGN_ENGINEER_PASSWORD="DesignPassword123!",
    )
    return create_app(settings=settings, seed_on_startup=True)


def _login(client: TestClient):
    assert (
        client.post(
            "/api/auth/login",
            json={"username": "design_engineer", "password": "DesignPassword123!"},
        ).status_code
        == 200
    )


def test_seed_pack_populates_all_6_parts_bom_and_suppliers(tmp_path: Path):
    app = _make_seeded_app(tmp_path)
    with TestClient(app) as client:
        _login(client)
        parts = client.get("/api/data/parts").json()
        assert len(parts) == 6
        assert {p["part_name"] for p in parts} == {
            "Air Intake Duct",
            "Rear Spoiler",
            "Front Splitter",
            "Splash Shield",
            "Front Grille",
            "Side Skirt",
        }

        bom = client.get("/api/data/bom").json()
        assert len(bom) == 12

        suppliers = client.get("/api/data/suppliers").json()
        assert any(s["tier"] == 1 for s in suppliers)
        assert any(s["tier"] == 2 for s in suppliers)
        assert any(s["is_single_source"] for s in suppliers)

        docs = client.get("/api/documents").json()
        assert docs["total"] == 3


def test_xlsx_bom_upload_hook_and_malformed_rollback(tmp_path: Path):
    hooked = []
    register_document_uploaded_listener(lambda doc_id: hooked.append(doc_id))

    wb = Workbook()
    ws = wb.active
    ws.append(
        [
            "part_number",
            "part_name",
            "parent_part_number",
            "part_id",
            "level",
            "material",
            "quantity",
            "vehicle_variants",
            "tier1_supplier",
            "tier2_supplier",
            "revision",
            "unit_cost",
        ]
    )
    ws.append(["FSP-NEW-999", "Custom Splitter Lip", "", "PART-FSP-003", 0, "CFRP", 1, "Track", "Vortex", "Apex", "Rev D", 145.5])
    buf = io.BytesIO()
    wb.save(buf)
    xlsx_bytes = buf.getvalue()

    app = _make_seeded_app(tmp_path)
    with TestClient(app) as client:
        _login(client)
        res = client.post(
            "/api/documents/upload",
            data={"folder_prefix": "bom", "part_tags": "PART-FSP-003"},
            files={
                "file": (
                    "custom_bom.xlsx",
                    xlsx_bytes,
                    "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                )
            },
        )
        assert res.status_code == 201
        body = res.json()
        assert body["parsed_bom_count"] == 1
        assert body["document"]["id"] in hooked

        # Malformed BOM marks FAILED without inserting partial rows
        before_count = len(client.get("/api/data/bom").json())
        bad_csv = b"part_number,part_name,level,material,quantity,revision,unit_cost\nOK-1,Good,0,ABS,1,A,10\nBAD-2,Bad,0,ABS,-5,A,10\n"
        bad = client.post(
            "/api/documents/upload",
            data={"folder_prefix": "bom", "part_tags": "PART-FSP-003"},
            files={"file": ("broken_bom.csv", bad_csv, "text/csv")},
        )
        assert bad.status_code == 201
        assert bad.json()["document"]["ingestion_status"] == "FAILED"
        assert "quantity" in bad.json()["document"]["error_message"].lower()
        assert len(client.get("/api/data/bom").json()) == before_count


def test_corrupt_pdf_extractor_fails_gracefully():
    text, err = extract_text("corrupt.pdf", b"not-a-real-pdf")
    assert text == ""
    assert err is not None and "corrupt.pdf" in err
