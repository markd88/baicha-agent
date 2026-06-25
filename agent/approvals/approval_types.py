from typing import Literal, TypeAlias

ApprovalDecision: TypeAlias = Literal[
    "deny",
    "allow_once",
    "allow_always_project",
]
