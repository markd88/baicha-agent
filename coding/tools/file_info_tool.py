import json
from datetime import UTC, datetime

from foundation.tools import ToolInput

from .tool_utils import ensure_existing_path


class FileInfoTool:
    name = "file_info"
    description = "Return metadata about a file or directory at an absolute path."
    input_schema = {
        "type": "object",
        "properties": {
            "path": {"type": "string"},
        },
        "required": ["path"],
    }

    async def invoke(self, tool_input: ToolInput) -> str:
        path = ensure_existing_path(tool_input["path"])
        info = path.stat()

        if path.is_dir():
            kind = "directory"
        elif path.is_file():
            kind = "file"
        else:
            kind = "other"

        created_timestamp = getattr(info, "st_birthtime", info.st_ctime)

        return json.dumps(
            {
                "path": str(path),
                "kind": kind,
                "size": info.st_size,
                "modified_time": datetime.fromtimestamp(info.st_mtime, tz=UTC).isoformat(),
                "created_time": datetime.fromtimestamp(created_timestamp, tz=UTC).isoformat(),
                "is_symlink": path.is_symlink(),
            }
        )
