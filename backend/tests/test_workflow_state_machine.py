import pytest
from fastapi import HTTPException

from app.core.roles import Role
from app.services.workflow_service import (
    ALLOWED_TRANSITIONS,
    EcrStatus,
    validate_transition,
)


def test_all_12_states_are_defined():
    expected = {
        "DRAFT",
        "ROLE1_RUNNING",
        "ROLE1_READY",
        "SUBMITTED_TO_MANAGER",
        "ROLE2_RUNNING",
        "ROLE2_READY",
        "SUBMITTED_TO_CCB",
        "RETURNED_TO_DESIGN_ENGINEER",
        "RETURNED_TO_MANAGER",
        "APPROVED",
        "ON_HOLD",
        "REJECTED",
    }
    assert {s.value for s in EcrStatus} == expected


def test_valid_transitions_matrix():
    for (src, dst), allowed_roles in ALLOWED_TRANSITIONS.items():
        for role in allowed_roles:
            # Must not raise
            validate_transition(src, dst, role)


def test_role1_cannot_approve_or_skip_to_ccb():
    illegal_jumps = [
        ("DRAFT", "APPROVED"),
        ("DRAFT", "SUBMITTED_TO_MANAGER"),
        ("DRAFT", "SUBMITTED_TO_CCB"),
        ("ROLE1_READY", "APPROVED"),
        ("ROLE1_READY", "SUBMITTED_TO_CCB"),
        ("ROLE1_READY", "ROLE2_READY"),
        ("ROLE1_RUNNING", "SUBMITTED_TO_MANAGER"),
        ("APPROVED", "DRAFT"),
        ("REJECTED", "SUBMITTED_TO_MANAGER"),
    ]
    for src, dst in illegal_jumps:
        with pytest.raises(HTTPException) as exc:
            validate_transition(src, dst, Role.DESIGN_ENGINEER.value)
        assert exc.value.status_code == 409


def test_unauthorized_roles_rejected_with_403():
    # Manager/Chief cannot run Role 1 or submit to manager
    for bad_role in (Role.ENGINEERING_MANAGER.value, Role.CHIEF_ENGINEER.value):
        with pytest.raises(HTTPException) as exc:
            validate_transition("DRAFT", "ROLE1_RUNNING", bad_role)
        assert exc.value.status_code == 403

        with pytest.raises(HTTPException) as exc:
            validate_transition("ROLE1_READY", "SUBMITTED_TO_MANAGER", bad_role)
        assert exc.value.status_code == 403

    # Design Engineer cannot approve CCB or submit to CCB
    with pytest.raises(HTTPException) as exc:
        validate_transition("SUBMITTED_TO_CCB", "APPROVED", Role.DESIGN_ENGINEER.value)
    assert exc.value.status_code == 403

    with pytest.raises(HTTPException) as exc:
        validate_transition("ROLE2_READY", "SUBMITTED_TO_CCB", Role.DESIGN_ENGINEER.value)
    assert exc.value.status_code == 403
