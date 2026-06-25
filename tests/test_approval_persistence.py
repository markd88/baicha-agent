import json
from pathlib import Path

import pytest

from agent.approvals.approval_persistence import FileApprovalPersistence
from agent.approvals.approval_types import ApprovalDecision
from coding.permissions.requires_approval import (
    CODING_TOOLS_REQUIRING_APPROVAL,
    requires_approval,
)


def test_approval_decision_accepts_expected_literals() -> None:
    deny: ApprovalDecision = "deny"
    allow_once: ApprovalDecision = "allow_once"
    allow_always_project: ApprovalDecision = "allow_always_project"

    assert (deny, allow_once, allow_always_project) == (
        "deny",
        "allow_once",
        "allow_always_project",
    )


def test_requires_approval_matches_default_protected_tool_names() -> None:
    assert CODING_TOOLS_REQUIRING_APPROVAL == {
        "bash",
        "write_file",
        "str_replace",
        "apply_patch",
        "mkdir",
        "move_path",
    }
    assert requires_approval("bash") is True
    assert requires_approval("read_file") is False


@pytest.mark.asyncio
async def test_file_approval_persistence_loads_empty_set_when_file_missing(tmp_path: Path) -> None:
    persistence = FileApprovalPersistence()

    assert await persistence.load_allow_list(str(tmp_path)) == set()


@pytest.mark.asyncio
async def test_file_approval_persistence_persists_allowed_tool_names(tmp_path: Path) -> None:
    persistence = FileApprovalPersistence()

    await persistence.persist_allowed_tool(str(tmp_path), "bash")
    await persistence.persist_allowed_tool(str(tmp_path), "write_file")
    await persistence.persist_allowed_tool(str(tmp_path), "bash")

    assert await persistence.load_allow_list(str(tmp_path)) == {"bash", "write_file"}
    stored = json.loads((tmp_path / ".helixent_permissions.json").read_text())
    assert stored == {"allowed_tools": ["bash", "write_file"]}
