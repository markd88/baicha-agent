from pathlib import Path
import re

from foundation.tools import ToolInput

HUNK_HEADER = re.compile(r"^@@ -(\d+)(?:,(\d+))? \+(\d+)(?:,(\d+))? @@$")


class ApplyPatchTool:
    name = "apply_patch"
    description = "Apply a unified diff patch to one or more files using absolute paths in the patch headers. File deletion is not supported."
    input_schema = {
        "type": "object",
        "properties": {
            "description": {"type": "string"},
            "patch": {"type": "string"},
        },
        "required": ["description", "patch"],
    }

    async def invoke(self, tool_input: ToolInput) -> str:
        patch = tool_input["patch"]
        files = parse_patch(patch)
        changed_files: list[str] = []

        for patch_file in files:
            if patch_file.new_path == "/dev/null":
                raise ValueError("File deletion (+++ /dev/null) is currently not supported by apply_patch.")
            if not patch_file.new_path.startswith("/"):
                raise ValueError(f"Patch paths must be absolute. Received: {patch_file.new_path}")

            target = Path(patch_file.new_path)
            original = target.read_text() if target.exists() else ""
            updated = apply_hunks(original, patch_file)
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text(updated)
            changed_files.append(str(target))

        return f"Applied patch to {len(changed_files)} file(s)."


class HunkLine:
    def __init__(self, line_type: str, text: str):
        self.type = line_type
        self.text = text


class PatchHunk:
    def __init__(self, old_start: int, old_count: int, new_start: int, new_count: int):
        self.old_start = old_start
        self.old_count = old_count
        self.new_start = new_start
        self.new_count = new_count
        self.lines: list[HunkLine] = []


class PatchFile:
    def __init__(self, old_path: str, new_path: str):
        self.old_path = old_path
        self.new_path = new_path
        self.hunks: list[PatchHunk] = []


def normalize_patch_path(raw_path: str) -> str:
    return raw_path.removeprefix("b/").removeprefix("a/")


def parse_patch(patch: str) -> list[PatchFile]:
    lines = patch.replace("\r\n", "\n").split("\n")
    files: list[PatchFile] = []
    current: PatchFile | None = None
    index = 0

    while index < len(lines):
        line = lines[index]
        if line.startswith("--- "):
            next_line = lines[index + 1] if index + 1 < len(lines) else ""
            if not next_line.startswith("+++ "):
                raise ValueError("Patch is missing +++ header after --- header.")
            current = PatchFile(
                old_path=normalize_patch_path(line[4:].strip()),
                new_path=normalize_patch_path(next_line[4:].strip()),
            )
            files.append(current)
            index += 2
            continue

        header = HUNK_HEADER.match(line)
        if header:
            if current is None:
                raise ValueError("Encountered hunk before file header.")
            hunk = PatchHunk(
                old_start=int(header.group(1)),
                old_count=int(header.group(2) or 1),
                new_start=int(header.group(3)),
                new_count=int(header.group(4) or 1),
            )
            index += 1
            while index < len(lines):
                hunk_line = lines[index]
                if hunk_line.startswith("@@ ") or hunk_line.startswith("--- "):
                    break
                if hunk_line == "\\ No newline at end of file":
                    index += 1
                    continue
                if hunk_line == "":
                    index += 1
                    continue

                prefix = hunk_line[0]
                text = hunk_line[1:]
                if prefix == " ":
                    hunk.lines.append(HunkLine("context", text))
                elif prefix == "-":
                    hunk.lines.append(HunkLine("delete", text))
                elif prefix == "+":
                    hunk.lines.append(HunkLine("add", text))
                else:
                    raise ValueError(f"Unsupported hunk line: {hunk_line}")
                index += 1
            current.hunks.append(hunk)
            continue

        index += 1

    if not files:
        raise ValueError("Patch does not contain any file changes.")
    return files


def validate_hunk_counts(hunk: PatchHunk, file_path: str) -> None:
    old_seen = 0
    new_seen = 0

    for line in hunk.lines:
        if line.type == "context":
            old_seen += 1
            new_seen += 1
        elif line.type == "delete":
            old_seen += 1
        else:
            new_seen += 1

    if old_seen != hunk.old_count or new_seen != hunk.new_count:
        raise ValueError(
            f"Hunk count mismatch for {file_path} at @@ -{hunk.old_start},{hunk.old_count} +{hunk.new_start},{hunk.new_count} @@. "
            f"Observed old={old_seen}, new={new_seen}."
        )


def apply_hunks(original: str, patch_file: PatchFile) -> str:
    source_lines = [] if original == "" else original.replace("\r\n", "\n").split("\n")
    output: list[str] = []
    source_index = 0

    for hunk in patch_file.hunks:
        validate_hunk_counts(hunk, patch_file.new_path)
        expected_index = hunk.old_start - 1

        while source_index < expected_index:
            output.append(source_lines[source_index] if source_index < len(source_lines) else "")
            source_index += 1

        for line in hunk.lines:
            actual = source_lines[source_index] if source_index < len(source_lines) else ""
            if line.type == "context":
                if actual != line.text:
                    raise ValueError(
                        f"Context mismatch in {patch_file.new_path} at line {source_index + 1}: expected {line.text!r}, got {actual!r}"
                    )
                output.append(actual)
                source_index += 1
            elif line.type == "delete":
                if actual != line.text:
                    raise ValueError(
                        f"Delete mismatch in {patch_file.new_path} at line {source_index + 1}: expected {line.text!r}, got {actual!r}"
                    )
                source_index += 1
            else:
                output.append(line.text)

    while source_index < len(source_lines):
        output.append(source_lines[source_index])
        source_index += 1

    return "\n".join(output)
