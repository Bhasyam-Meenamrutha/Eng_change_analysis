from enum import Enum
from typing import Dict, List


class Role(str, Enum):
    DESIGN_ENGINEER = "design_engineer"
    ENGINEERING_MANAGER = "engineering_manager"
    CHIEF_ENGINEER = "chief_engineer"


ROLE_METADATA: Dict[Role, Dict[str, object]] = {
    Role.DESIGN_ENGINEER: {
        "label": "Design Engineer (Creator)",
        "landing_route": "/design-engineer/dashboard",
        "permissions": [
            "ecr:create",
            "ecr:upload",
            "ecr:revise",
            "agent:change_request",
            "agent:cad_bom",
            "cad:edit",
            "rag:chat",
        ],
    },
    Role.ENGINEERING_MANAGER: {
        "label": "Engineering Manager / Lead Reviewer",
        "landing_route": "/manager/dashboard",
        "permissions": [
            "ecr:review",
            "ecr:return_to_design_engineer",
            "ecr:submit_to_ccb",
            "agent:supplier",
            "agent:manufacturing",
            "agent:cost_risk",
            "cad:view",
            "rag:chat",
        ],
    },
    Role.CHIEF_ENGINEER: {
        "label": "Chief Engineer / CCB Approver",
        "landing_route": "/ccb/dashboard",
        "permissions": [
            "ccb:view_all",
            "ccb:comment",
            "ccb:comment_edit",
            "ccb:approve",
            "ccb:hold",
            "ccb:reject",
            "ccb:route_return",
            "report:export",
            "cad:view",
            "rag:chat",
        ],
    },
}


def get_role_label(role: Role) -> str:
    return str(ROLE_METADATA[role]["label"])


def get_landing_route(role: Role) -> str:
    return str(ROLE_METADATA[role]["landing_route"])


def get_role_permissions(role: Role) -> List[str]:
    return list(ROLE_METADATA[role]["permissions"])  # type: ignore[arg-type]
