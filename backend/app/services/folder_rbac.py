from typing import Dict, List, Set

from app.core.roles import Role

MANAGED_FOLDERS: List[str] = [
    "ecr",
    "bom",
    "cad",
    "reference",
    "knowledge",
    "reports",
]

ALL_ROLES: Set[Role] = {
    Role.DESIGN_ENGINEER,
    Role.ENGINEERING_MANAGER,
    Role.CHIEF_ENGINEER,
}

# Upload & archive permissions match BL-003 exactly.
# reports/ is system-written in BL-010 and cannot be manually uploaded/deleted.
FOLDER_WRITE_ROLES: Dict[str, Set[Role]] = {
    "ecr": {Role.DESIGN_ENGINEER},
    "bom": {Role.DESIGN_ENGINEER},
    "cad": {Role.DESIGN_ENGINEER},
    "reference": {Role.DESIGN_ENGINEER, Role.ENGINEERING_MANAGER},
    "knowledge": {Role.ENGINEERING_MANAGER, Role.CHIEF_ENGINEER},
    "reports": set(),
}

FOLDER_READ_ROLES: Dict[str, Set[Role]] = {folder: set(ALL_ROLES) for folder in MANAGED_FOLDERS}


def normalize_folder_prefix(folder_prefix: str) -> str:
    return (folder_prefix or "").strip().strip("/").lower()


def is_valid_folder(folder_prefix: str) -> bool:
    return normalize_folder_prefix(folder_prefix) in FOLDER_WRITE_ROLES


def can_upload_to_folder(role: Role, folder_prefix: str) -> bool:
    folder = normalize_folder_prefix(folder_prefix)
    return role in FOLDER_WRITE_ROLES.get(folder, set())


def can_archive_in_folder(role: Role, folder_prefix: str) -> bool:
    return can_upload_to_folder(role, folder_prefix)


def can_read_folder(role: Role, folder_prefix: str) -> bool:
    folder = normalize_folder_prefix(folder_prefix)
    return role in FOLDER_READ_ROLES.get(folder, set())


def allowed_upload_folders_for_role(role: Role) -> List[str]:
    return [folder for folder in MANAGED_FOLDERS if role in FOLDER_WRITE_ROLES[folder]]
