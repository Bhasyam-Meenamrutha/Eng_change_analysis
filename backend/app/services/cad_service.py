import json
import sys
from pathlib import Path
from typing import Dict, List, Optional, Tuple

from fastapi import HTTPException, status

from app.services.storage import StorageProvider

REPO_ROOT = Path(__file__).resolve().parents[3]
CAD_SRC = REPO_ROOT / "cad_engine" / "src"
if str(CAD_SRC) not in sys.path:
    sys.path.insert(0, str(CAD_SRC))

from cad_engine.engine import CadEngine  # noqa: E402
from cad_engine.models import SCRIPTED_CLASH_SCENARIOS  # noqa: E402

ALLOWED_ASSET_FILENAMES = {
    "assembly.glb": "model/gltf-binary",
    "heatmap.json": "application/json",
    "analysis_result.json": "application/json",
}


class CadService:
    """Thin FastAPI-facing wrapper storing GLB/heatmap/JSON via BL-003 StorageProvider."""

    def __init__(self, storage: StorageProvider) -> None:
        self._storage = storage
        self._engine = CadEngine(prefer_occt=True)
        self._cache: Dict[str, Dict] = {}

    def _asset_key(self, analysis_id: str, filename: str) -> str:
        return f"cad/analyses/{analysis_id}/{filename}"

    def list_parts(self) -> List[Dict]:
        return [spec.to_dict() for spec in self._engine.list_parts()]

    def list_scenarios(self) -> Dict:
        return dict(SCRIPTED_CLASH_SCENARIOS)

    def run_analysis(
        self,
        part_id: str,
        parameters: Optional[Dict[str, float]] = None,
        include_fix_suggestions: bool = True,
    ) -> Dict:
        try:
            result, glb_bytes, heatmap_payload = self._engine.analyze(
                part_id=part_id.strip().upper(),
                parameters=parameters,
                include_fix_suggestions=include_fix_suggestions,
            )
        except KeyError as exc:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=str(exc),
            ) from exc
        except ValueError as exc:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail=str(exc),
            ) from exc

        res_dict = result.to_dict()
        self._storage.put_bytes(
            self._asset_key(result.analysis_id, "assembly.glb"),
            glb_bytes,
            "model/gltf-binary",
        )
        self._storage.put_bytes(
            self._asset_key(result.analysis_id, "heatmap.json"),
            json.dumps(heatmap_payload).encode("utf-8"),
            "application/json",
        )
        self._storage.put_bytes(
            self._asset_key(result.analysis_id, "analysis_result.json"),
            json.dumps(res_dict).encode("utf-8"),
            "application/json",
        )
        self._cache[result.analysis_id] = res_dict
        return res_dict

    def get_analysis(self, analysis_id: str) -> Dict:
        if analysis_id in self._cache:
            return self._cache[analysis_id]
        key = self._asset_key(analysis_id, "analysis_result.json")
        try:
            raw = self._storage.get_bytes(key)
        except FileNotFoundError as exc:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Analysis '{analysis_id}' not found.",
            ) from exc
        data = json.loads(raw.decode("utf-8"))
        self._cache[analysis_id] = data
        return data

    def get_asset(self, analysis_id: str, filename: str) -> Tuple[bytes, str]:
        if "\x00" in filename or "/" in filename or "\\" in filename or ".." in filename:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Invalid asset filename.",
            )
        if filename not in ALLOWED_ASSET_FILENAMES:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Asset '{filename}' not available.",
            )
        key = self._asset_key(analysis_id, filename)
        try:
            data = self._storage.get_bytes(key)
        except FileNotFoundError as exc:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Asset '{filename}' not found for analysis '{analysis_id}'.",
            ) from exc
        return data, ALLOWED_ASSET_FILENAMES[filename]

    def apply_fix(self, analysis_id: str, suggestion_id: str) -> Dict:
        prior = self.get_analysis(analysis_id)
        match = next(
            (s for s in prior.get("fix_suggestions", []) if s["suggestion_id"] == suggestion_id),
            None,
        )
        if not match:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Fix suggestion '{suggestion_id}' not found on '{analysis_id}'.",
            )
        patched_params = dict(prior.get("parameters_applied", {}))
        for pname, change in match["parameter_changes"].items():
            patched_params[pname] = float(change["after"])
        return self.run_analysis(
            part_id=prior["modified_part_id"],
            parameters=patched_params,
            include_fix_suggestions=True,
        )
