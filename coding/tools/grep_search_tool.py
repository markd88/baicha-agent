import asyncio

from foundation.tools import ToolInput

from .tool_utils import ensure_directory_path, truncate_text

DEFAULT_LIMIT = 200
DEFAULT_MAX_CHARS = 12000


class GrepSearchTool:
    name = "grep_search"
    description = "Search file contents with ripgrep under an absolute directory."
    input_schema = {
        "type": "object",
        "properties": {
            "path": {"type": "string"},
            "pattern": {"type": "string"},
            "glob": {"type": "string"},
            "case_sensitive": {"type": "boolean"},
            "limit": {"type": "integer"},
            "max_chars": {"type": "integer"},
        },
        "required": ["path", "pattern"],
    }

    async def invoke(self, tool_input: ToolInput) -> str:
        root = ensure_directory_path(tool_input["path"])
        pattern = tool_input["pattern"]
        glob_pattern = tool_input.get("glob")
        case_sensitive = bool(tool_input.get("case_sensitive", False))
        limit = int(tool_input.get("limit", DEFAULT_LIMIT))
        max_chars = int(tool_input.get("max_chars", DEFAULT_MAX_CHARS))

        command = ["rg", "--line-number", "--no-heading"]
        if not case_sensitive:
            command.append("--ignore-case")
        if glob_pattern:
            command.extend(["--glob", glob_pattern])
        command.extend([pattern, str(root)])

        try:
            process = await asyncio.create_subprocess_exec(
                *command,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE,
            )
        except FileNotFoundError as error:
            raise RuntimeError(
                "Failed to run 'rg' (ripgrep). Please ensure ripgrep is installed and available in PATH."
            ) from error

        stdout, stderr = await process.communicate()
        exit_code = process.returncode

        if exit_code not in (0, 1):
            raise RuntimeError(f"grep_search failed with exit code {exit_code}: {stderr.decode()}")

        matches = stdout.decode().splitlines()
        shown_matches = matches[:limit]
        body, text_truncated = truncate_text("\n".join(shown_matches), max_chars)
        truncated = text_truncated or len(shown_matches) < len(matches)

        summary = (
            f"Found {len(shown_matches)} of {len(matches)} matches for {pattern}"
            if len(shown_matches) < len(matches)
            else f"Found {len(matches)} matches for {pattern}"
        )
        if not body:
            return summary
        return f"{summary}\n{body}"
