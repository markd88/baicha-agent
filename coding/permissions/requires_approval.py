CODING_TOOLS_REQUIRING_APPROVAL: set[str] = {
    "bash",
    "write_file",
    "str_replace",
    "apply_patch",
    "mkdir",
    "move_path",
}


def requires_approval(tool_name: str) -> bool:
    return tool_name in CODING_TOOLS_REQUIRING_APPROVAL
