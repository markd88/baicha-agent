import json
from pathlib import Path
from typing import Protocol


class ApprovalPersistence(Protocol):
    async def load_allow_list(self, cwd: str) -> set[str]:
        ...

    async def persist_allowed_tool(self, cwd: str, tool_name: str) -> None:
        ...


class FileApprovalPersistence:
    def __init__(self, file_name: str = ".helixent_permissions.json"):
        self._file_name = file_name

    def _file_path(self, cwd: str) -> Path:
        return Path(cwd) / self._file_name

    async def load_allow_list(self, cwd: str) -> set[str]:
        path = self._file_path(cwd)
        if not path.is_file():
            return set()

        payload = json.loads(path.read_text())
        allowed_tools = payload.get("allowed_tools", [])
        if not isinstance(allowed_tools, list) or not all(isinstance(item, str) for item in allowed_tools):
            raise ValueError("approval persistence file must contain string list `allowed_tools`")
        return set(allowed_tools)

    async def persist_allowed_tool(self, cwd: str, tool_name: str) -> None:
        allowed_tools = await self.load_allow_list(cwd)
        allowed_tools.add(tool_name)
        payload = {"allowed_tools": sorted(allowed_tools)}
        self._file_path(cwd).write_text(json.dumps(payload, indent=2) + "\n")
