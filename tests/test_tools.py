import asyncio
import json
from pathlib import Path

import pytest

from coding.tools.apply_patch_tool import ApplyPatchTool
from coding.tools.ask_user_question_tool import AskUserQuestionTool
from coding.tools.bash_tool import BashTool
from coding.tools.file_info_tool import FileInfoTool
from coding.tools.glob_search_tool import GlobSearchTool
from coding.tools.grep_search_tool import GrepSearchTool
from coding.tools.list_files_tool import ListFilesTool
from coding.tools.mkdir_tool import MkdirTool
from coding.tools.move_path_tool import MovePathTool
from coding.tools.read_file_tool import ReadFileTool
from coding.tools.str_replace_tool import StrReplaceTool
from coding.tools.write_file_tool import WriteFileTool
from foundation.tool_result import error_tool_result, ok_tool_result
from foundation.tools import (
    ToolDefinition,
    ToolInputValidationError,
    ToolRegistry,
    get_tool_definition,
    get_tool_parameters,
    validate_tool_input,
)


@pytest.mark.asyncio
async def test_read_file_tool_returns_file_contents(tmp_path: Path):
    file_path = tmp_path / "hello.txt"
    file_path.write_text("hello world")

    tool = ReadFileTool()

    result = await tool.invoke({"path": str(file_path)})

    assert result == "hello world"
    assert tool.input_schema["required"] == ["path"]


@pytest.mark.asyncio
async def test_write_file_tool_writes_file_contents(tmp_path: Path):
    file_path = tmp_path / "output.txt"

    tool = WriteFileTool()

    result = await tool.invoke(
        {
            "path": str(file_path),
            "content": "written by tool",
        }
    )

    assert file_path.read_text() == "written by tool"
    assert result == "OK"
    assert tool.input_schema["required"] == ["path", "content"]


@pytest.mark.asyncio
async def test_bash_tool_runs_command():
    tool = BashTool()

    result = await tool.invoke(
        {
            "command": "printf 'hello from bash'",
        }
    )

    assert result == "hello from bash"
    assert tool.input_schema["required"] == ["command"]


@pytest.mark.asyncio
async def test_list_files_lists_sorted_entries_and_suffixes_directories(tmp_path: Path):
    (tmp_path / "z.txt").write_text("z")
    (tmp_path / "a_dir").mkdir()
    (tmp_path / "a_dir" / "nested.txt").write_text("nested")
    (tmp_path / "m.txt").write_text("m")

    tool = ListFilesTool()

    result = await tool.invoke({"path": str(tmp_path)})

    assert result == (
        f"Listed 3 entries under {tmp_path}\n"
        "a_dir/\n"
        "m.txt\n"
        "z.txt"
    )


@pytest.mark.asyncio
async def test_list_files_supports_recursion_and_max_depth(tmp_path: Path):
    (tmp_path / "src").mkdir()
    (tmp_path / "src" / "pkg").mkdir()
    (tmp_path / "src" / "pkg" / "deep.txt").write_text("deep")
    (tmp_path / "src" / "top.txt").write_text("top")

    tool = ListFilesTool()

    result = await tool.invoke({"path": str(tmp_path), "recursive": True, "max_depth": 1})

    assert result == (
        f"Listed 3 entries under {tmp_path}\n"
        "src/\n"
        "src/pkg/\n"
        "src/top.txt"
    )


@pytest.mark.asyncio
async def test_list_files_respects_limit_and_marks_summary(tmp_path: Path):
    for index in range(3):
        (tmp_path / f"file{index}.txt").write_text(str(index))

    tool = ListFilesTool()

    result = await tool.invoke({"path": str(tmp_path), "limit": 2})

    assert result == (
        f"Listed 2 of 3 entries under {tmp_path}\n"
        "file0.txt\n"
        "file1.txt"
    )


@pytest.mark.asyncio
async def test_list_files_truncates_long_output(tmp_path: Path):
    (tmp_path / "alpha.txt").write_text("a")
    (tmp_path / "beta.txt").write_text("b")

    tool = ListFilesTool()

    result = await tool.invoke({"path": str(tmp_path), "max_chars": 5})

    assert f"Listed 2 entries under {tmp_path}\n" in result
    assert "... [truncated " in result


@pytest.mark.asyncio
async def test_list_files_rejects_relative_or_non_directory_paths(tmp_path: Path):
    tool = ListFilesTool()
    file_path = tmp_path / "file.txt"
    file_path.write_text("x")

    with pytest.raises(ValueError, match="Path must be absolute"):
        await tool.invoke({"path": "relative/path"})

    with pytest.raises(ValueError, match="Path exists but is not a directory"):
        await tool.invoke({"path": str(file_path)})


@pytest.mark.asyncio
async def test_glob_search_returns_sorted_absolute_matches(tmp_path: Path):
    (tmp_path / "src").mkdir()
    (tmp_path / "src" / "b.py").write_text("b")
    (tmp_path / "src" / "a.py").write_text("a")
    (tmp_path / "src" / "a.txt").write_text("x")

    tool = GlobSearchTool()

    result = await tool.invoke({"path": str(tmp_path), "pattern": "src/**/*.py"})

    assert result == (
        "Found 2 files matching src/**/*.py\n"
        f"{tmp_path / 'src' / 'a.py'}\n"
        f"{tmp_path / 'src' / 'b.py'}"
    )


@pytest.mark.asyncio
async def test_glob_search_respects_limit_and_zero_match_success(tmp_path: Path):
    (tmp_path / "a.py").write_text("a")
    (tmp_path / "b.py").write_text("b")

    tool = GlobSearchTool()

    limited = await tool.invoke({"path": str(tmp_path), "pattern": "*.py", "limit": 1})
    empty = await tool.invoke({"path": str(tmp_path), "pattern": "*.ts"})

    assert limited == f"Found 1 of 2 files matching *.py\n{tmp_path / 'a.py'}"
    assert empty == "Found 0 files matching *.ts"


@pytest.mark.asyncio
async def test_glob_search_rejects_invalid_directory(tmp_path: Path):
    tool = GlobSearchTool()

    with pytest.raises(ValueError, match="Path must be absolute"):
        await tool.invoke({"path": "relative/path", "pattern": "*.py"})

    with pytest.raises(ValueError, match="Directory does not exist"):
        await tool.invoke({"path": str(tmp_path / 'missing'), "pattern": "*.py"})


class FakeProcess:
    def __init__(self, stdout: str, stderr: str = "", returncode: int = 0):
        self._stdout = stdout.encode()
        self._stderr = stderr.encode()
        self.returncode = returncode

    async def communicate(self):
        return self._stdout, self._stderr


@pytest.mark.asyncio
async def test_grep_search_returns_line_numbered_matches_and_uses_ignore_case_by_default(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
):
    captured: dict[str, tuple[str, ...]] = {}

    async def fake_create_subprocess_exec(*command, **kwargs):
        captured["command"] = command
        return FakeProcess("a.txt:1:needle\nb.txt:2:NEEDLE")

    monkeypatch.setattr(asyncio, "create_subprocess_exec", fake_create_subprocess_exec)

    tool = GrepSearchTool()
    result = await tool.invoke({"path": str(tmp_path), "pattern": "needle"})

    assert result == "Found 2 matches for needle\na.txt:1:needle\nb.txt:2:NEEDLE"
    assert captured["command"] == (
        "rg",
        "--line-number",
        "--no-heading",
        "--ignore-case",
        "needle",
        str(tmp_path),
    )


@pytest.mark.asyncio
async def test_grep_search_supports_glob_and_case_sensitive_flag(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
):
    captured: dict[str, tuple[str, ...]] = {}

    async def fake_create_subprocess_exec(*command, **kwargs):
        captured["command"] = command
        return FakeProcess("src/app.py:3:Needle")

    monkeypatch.setattr(asyncio, "create_subprocess_exec", fake_create_subprocess_exec)

    tool = GrepSearchTool()
    result = await tool.invoke(
        {
            "path": str(tmp_path),
            "pattern": "Needle",
            "glob": "*.py",
            "case_sensitive": True,
        }
    )

    assert result == "Found 1 matches for Needle\nsrc/app.py:3:Needle"
    assert captured["command"] == (
        "rg",
        "--line-number",
        "--no-heading",
        "--glob",
        "*.py",
        "Needle",
        str(tmp_path),
    )


@pytest.mark.asyncio
async def test_grep_search_treats_exit_code_one_as_no_match_success(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
):
    async def fake_create_subprocess_exec(*command, **kwargs):
        return FakeProcess("", returncode=1)

    monkeypatch.setattr(asyncio, "create_subprocess_exec", fake_create_subprocess_exec)

    tool = GrepSearchTool()
    result = await tool.invoke({"path": str(tmp_path), "pattern": "needle"})

    assert result == "Found 0 matches for needle"


@pytest.mark.asyncio
async def test_grep_search_respects_limit(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    async def fake_create_subprocess_exec(*command, **kwargs):
        return FakeProcess("a:1:x\nb:2:x\nc:3:x")

    monkeypatch.setattr(asyncio, "create_subprocess_exec", fake_create_subprocess_exec)

    tool = GrepSearchTool()
    result = await tool.invoke({"path": str(tmp_path), "pattern": "x", "limit": 2})

    assert result == "Found 2 of 3 matches for x\na:1:x\nb:2:x"


@pytest.mark.asyncio
async def test_grep_search_raises_for_missing_rg(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    async def fake_create_subprocess_exec(*command, **kwargs):
        raise FileNotFoundError("rg not found")

    monkeypatch.setattr(asyncio, "create_subprocess_exec", fake_create_subprocess_exec)

    tool = GrepSearchTool()

    with pytest.raises(RuntimeError, match=r"Failed to run 'rg' \(ripgrep\)"):
        await tool.invoke({"path": str(tmp_path), "pattern": "needle"})


@pytest.mark.asyncio
async def test_grep_search_rejects_invalid_directory(tmp_path: Path):
    tool = GrepSearchTool()

    with pytest.raises(ValueError, match="Path must be absolute"):
        await tool.invoke({"path": "relative/path", "pattern": "needle"})

    with pytest.raises(ValueError, match="Directory does not exist"):
        await tool.invoke({"path": str(tmp_path / 'missing'), "pattern": "needle"})


@pytest.mark.asyncio
async def test_str_replace_replaces_all_occurrences_when_count_omitted(tmp_path: Path):
    file_path = tmp_path / "multi.txt"
    file_path.write_text("a x b x c\n")

    tool = StrReplaceTool()
    result = await tool.invoke({"path": str(file_path), "old": "x", "new": "y"})

    assert result == f"Replaced 2 occurrence(s) in {file_path}"
    assert file_path.read_text() == "a y b y c\n"


@pytest.mark.asyncio
async def test_str_replace_replaces_at_most_count_occurrences(tmp_path: Path):
    file_path = tmp_path / "limited.txt"
    file_path.write_text("one two one three\n")

    tool = StrReplaceTool()
    result = await tool.invoke({"path": str(file_path), "old": "one", "new": "ONE", "count": 1})

    assert result == f"Replaced 1 occurrence(s) in {file_path}"
    assert file_path.read_text() == "ONE two one three\n"


@pytest.mark.asyncio
async def test_str_replace_returns_noop_when_count_zero(tmp_path: Path):
    file_path = tmp_path / "zero.txt"
    file_path.write_text("abc\n")

    tool = StrReplaceTool()
    result = await tool.invoke({"path": str(file_path), "old": "b", "new": "Z", "count": 0})

    assert result == f"No replacements requested (count=0) in {file_path}"
    assert file_path.read_text() == "abc\n"


@pytest.mark.asyncio
async def test_str_replace_raises_for_missing_file(tmp_path: Path):
    tool = StrReplaceTool()
    file_path = tmp_path / "missing.txt"

    with pytest.raises(ValueError, match=f"File does not exist: {file_path}"):
        await tool.invoke({"path": str(file_path), "old": "a", "new": "b"})


@pytest.mark.asyncio
async def test_str_replace_raises_for_empty_old(tmp_path: Path):
    file_path = tmp_path / "empty-old.txt"
    file_path.write_text("x\n")

    tool = StrReplaceTool()

    with pytest.raises(ValueError, match="`old` must be a non-empty string"):
        await tool.invoke({"path": str(file_path), "old": "", "new": "y"})


@pytest.mark.asyncio
async def test_str_replace_raises_when_old_not_found(tmp_path: Path):
    file_path = tmp_path / "nofind.txt"
    file_path.write_text("stable\n")

    tool = StrReplaceTool()

    with pytest.raises(ValueError, match=rf"No occurrences of 'old' found in {file_path}\."):
        await tool.invoke({"path": str(file_path), "old": "nope", "new": "yes"})


@pytest.mark.asyncio
async def test_str_replace_raises_for_relative_or_directory_path(tmp_path: Path):
    tool = StrReplaceTool()

    with pytest.raises(ValueError, match="Path must be absolute"):
        await tool.invoke({"path": "relative/file.txt", "old": "a", "new": "b"})

    with pytest.raises(ValueError, match=f"Path exists but is not a file: {tmp_path}"):
        await tool.invoke({"path": str(tmp_path), "old": "a", "new": "b"})


@pytest.mark.asyncio
async def test_apply_patch_applies_a_simple_patch_to_an_existing_file(tmp_path: Path):
    file_path = tmp_path / "demo.txt"
    file_path.write_text("alpha\nbeta\n")

    patch = "\n".join(
        [
            f"--- {file_path}",
            f"+++ {file_path}",
            "@@ -1,2 +1,2 @@",
            " alpha",
            "-beta",
            "+gamma",
            "",
        ]
    )

    tool = ApplyPatchTool()
    result = await tool.invoke({"description": "Patch demo file", "patch": patch})

    assert result == "Applied patch to 1 file(s)."
    assert file_path.read_text() == "alpha\ngamma\n"


@pytest.mark.asyncio
async def test_apply_patch_creates_a_new_file_from_patch(tmp_path: Path):
    file_path = tmp_path / "nested" / "new.txt"

    patch = "\n".join(
        [
            "--- /dev/null",
            f"+++ {file_path}",
            "@@ -0,0 +1,2 @@",
            "+hello",
            "+world",
            "",
        ]
    )

    tool = ApplyPatchTool()
    result = await tool.invoke({"description": "Create new file", "patch": patch})

    assert result == "Applied patch to 1 file(s)."
    assert file_path.read_text() == "hello\nworld"


@pytest.mark.asyncio
async def test_apply_patch_rejects_file_deletion_patches(tmp_path: Path):
    file_path = tmp_path / "demo.txt"

    patch = "\n".join(
        [
            f"--- {file_path}",
            "+++ /dev/null",
            "@@ -1,1 +0,0 @@",
            "-hello",
            "",
        ]
    )

    tool = ApplyPatchTool()

    with pytest.raises(ValueError, match=r"File deletion \(\+\+\+ /dev/null\) is currently not supported"):
        await tool.invoke({"description": "Delete file", "patch": patch})


@pytest.mark.asyncio
async def test_apply_patch_fails_when_hunk_counts_do_not_match_contents(tmp_path: Path):
    file_path = tmp_path / "demo.txt"
    file_path.write_text("alpha\nbeta\n")

    patch = "\n".join(
        [
            f"--- {file_path}",
            f"+++ {file_path}",
            "@@ -1,1 +1,1 @@",
            " alpha",
            "-beta",
            "+gamma",
            "",
        ]
    )

    tool = ApplyPatchTool()

    with pytest.raises(ValueError, match="Hunk count mismatch"):
        await tool.invoke({"description": "Bad hunk counts", "patch": patch})


@pytest.mark.asyncio
async def test_apply_patch_rejects_relative_paths_in_patch(tmp_path: Path):
    _ = tmp_path
    patch = "\n".join(
        [
            "--- demo.txt",
            "+++ demo.txt",
            "@@ -0,0 +1,1 @@",
            "+hello",
            "",
        ]
    )

    tool = ApplyPatchTool()

    with pytest.raises(ValueError, match="Patch paths must be absolute"):
        await tool.invoke({"description": "Relative path patch", "patch": patch})


@pytest.mark.asyncio
async def test_file_info_returns_json_metadata_for_file(tmp_path: Path):
    file_path = tmp_path / "demo.txt"
    file_path.write_text("hello")

    tool = FileInfoTool()
    result = json.loads(await tool.invoke({"path": str(file_path)}))

    assert result["path"] == str(file_path)
    assert result["kind"] == "file"
    assert result["size"] == 5
    assert "T" in result["modified_time"]
    assert "T" in result["created_time"]
    assert result["is_symlink"] is False


@pytest.mark.asyncio
async def test_file_info_returns_json_metadata_for_directory(tmp_path: Path):
    tool = FileInfoTool()
    result = json.loads(await tool.invoke({"path": str(tmp_path)}))

    assert result["path"] == str(tmp_path)
    assert result["kind"] == "directory"


@pytest.mark.asyncio
async def test_file_info_rejects_relative_or_missing_paths(tmp_path: Path):
    tool = FileInfoTool()

    with pytest.raises(ValueError, match="Path must be absolute"):
        await tool.invoke({"path": "relative/path"})

    with pytest.raises(ValueError, match=f"Path does not exist: {tmp_path / 'missing'}"):
        await tool.invoke({"path": str(tmp_path / "missing")})


@pytest.mark.asyncio
async def test_mkdir_creates_nested_directories_recursively_by_default(tmp_path: Path):
    target = tmp_path / "a" / "b"

    tool = MkdirTool()
    result = await tool.invoke({"path": str(target)})

    assert result == f"Created directory: {target}"
    assert target.is_dir()


@pytest.mark.asyncio
async def test_mkdir_succeeds_when_directory_already_exists(tmp_path: Path):
    target = tmp_path / "existing"
    target.mkdir()

    tool = MkdirTool()
    result = await tool.invoke({"path": str(target)})

    assert result == f"Created directory: {target}"
    assert target.is_dir()


@pytest.mark.asyncio
async def test_mkdir_rejects_relative_paths_and_file_targets(tmp_path: Path):
    target = tmp_path / "file.txt"
    target.write_text("x")

    tool = MkdirTool()

    with pytest.raises(ValueError, match="Path must be absolute"):
        await tool.invoke({"path": "relative/path"})

    with pytest.raises(ValueError, match=f"Path exists but is not a directory: {target}"):
        await tool.invoke({"path": str(target)})


@pytest.mark.asyncio
async def test_move_path_moves_file_successfully(tmp_path: Path):
    source = tmp_path / "from.txt"
    target = tmp_path / "to.txt"
    source.write_text("hello")

    tool = MovePathTool()
    result = await tool.invoke({"from": str(source), "to": str(target)})

    assert result == f"Moved path from {source} to {target}"
    assert not source.exists()
    assert target.read_text() == "hello"


@pytest.mark.asyncio
async def test_move_path_moves_directory_successfully(tmp_path: Path):
    source = tmp_path / "from_dir"
    target = tmp_path / "to_dir"
    source.mkdir()
    (source / "nested.txt").write_text("nested")

    tool = MovePathTool()
    result = await tool.invoke({"from": str(source), "to": str(target)})

    assert result == f"Moved path from {source} to {target}"
    assert not source.exists()
    assert (target / "nested.txt").read_text() == "nested"


@pytest.mark.asyncio
async def test_move_path_rejects_relative_missing_existing_or_same_paths(tmp_path: Path):
    source = tmp_path / "from.txt"
    source.write_text("hello")
    existing = tmp_path / "existing.txt"
    existing.write_text("taken")

    tool = MovePathTool()

    with pytest.raises(ValueError, match="Path must be absolute"):
        await tool.invoke({"from": "relative/path", "to": str(tmp_path / "to.txt")})

    with pytest.raises(ValueError, match=f"Path does not exist: {tmp_path / 'missing.txt'}"):
        await tool.invoke({"from": str(tmp_path / "missing.txt"), "to": str(tmp_path / "to.txt")})

    with pytest.raises(ValueError, match=f"Destination already exists: {existing}"):
        await tool.invoke({"from": str(source), "to": str(existing)})

    with pytest.raises(ValueError, match=f"Source and destination must be different: {source}"):
        await tool.invoke({"from": str(source), "to": str(source)})


@pytest.mark.asyncio
async def test_move_path_rejects_missing_destination_parent(tmp_path: Path):
    source = tmp_path / "from.txt"
    source.write_text("hello")
    target = tmp_path / "missing" / "to.txt"

    tool = MovePathTool()

    with pytest.raises(ValueError, match=f"Destination parent does not exist: {target.parent}"):
        await tool.invoke({"from": str(source), "to": str(target)})


@pytest.mark.asyncio
async def test_ask_user_question_returns_callback_result_for_single_select():
    captured: dict[str, object] = {}

    async def callback(params: dict[str, object]) -> dict[str, object]:
        captured["params"] = params
        return {"answers": [{"question_index": 0, "selected_labels": ["A"]}]}

    tool = AskUserQuestionTool(callback)
    result = json.loads(
        await tool.invoke(
            {
                "questions": [
                    {
                        "question": "Pick one?",
                        "header": "Choice",
                        "options": [
                            {"label": "A", "description": "Option A"},
                            {"label": "B", "description": "Option B"},
                        ],
                        "multi_select": False,
                    }
                ]
            }
        )
    )

    assert result == {"answers": [{"question_index": 0, "selected_labels": ["A"]}]}
    assert captured["params"] == {
        "questions": [
            {
                "question": "Pick one?",
                "header": "Choice",
                "options": [
                    {"label": "A", "description": "Option A"},
                    {"label": "B", "description": "Option B"},
                ],
                "multi_select": False,
            }
        ]
    }


@pytest.mark.asyncio
async def test_ask_user_question_accepts_valid_multi_select_payload():
    async def callback(params: dict[str, object]) -> dict[str, object]:
        return {"answers": [{"question_index": 0, "selected_labels": ["A", "B"]}]}

    tool = AskUserQuestionTool(callback)
    result = json.loads(
        await tool.invoke(
            {
                "questions": [
                    {
                        "question": "Pick many?",
                        "header": "Choices",
                        "options": [
                            {"label": "A", "description": "Option A"},
                            {"label": "B", "description": "Option B", "preview": "preview"},
                        ],
                        "multi_select": True,
                    }
                ]
            }
        )
    )

    assert result == {"answers": [{"question_index": 0, "selected_labels": ["A", "B"]}]}


@pytest.mark.asyncio
async def test_ask_user_question_rejects_invalid_question_shapes():
    async def callback(params: dict[str, object]) -> dict[str, object]:
        return {"answers": [{"question_index": 0, "selected_labels": ["A"]}]}

    tool = AskUserQuestionTool(callback)

    with pytest.raises(ValueError, match=r"`questions` must contain between 1 and 4 items"):
        await tool.invoke({"questions": []})

    with pytest.raises(ValueError, match=r"`questions` must contain between 1 and 4 items"):
        await tool.invoke({"questions": [{}, {}, {}, {}, {}]})

    with pytest.raises(ValueError, match=r"must have between 2 and 4 options"):
        await tool.invoke(
            {
                "questions": [
                    {
                        "question": "Pick one?",
                        "header": "Choice",
                        "options": [{"label": "A", "description": "Option A"}],
                        "multi_select": False,
                    }
                ]
            }
        )

    with pytest.raises(ValueError, match=r"longer than 12 characters"):
        await tool.invoke(
            {
                "questions": [
                    {
                        "question": "Pick one?",
                        "header": "Header too long",
                        "options": [
                            {"label": "A", "description": "Option A"},
                            {"label": "B", "description": "Option B"},
                        ],
                        "multi_select": False,
                    }
                ]
            }
        )


@pytest.mark.asyncio
async def test_ask_user_question_rejects_invalid_callback_results():
    params = {
        "questions": [
            {
                "question": "Pick one?",
                "header": "Choice",
                "options": [
                    {"label": "A", "description": "Option A"},
                    {"label": "B", "description": "Option B"},
                ],
                "multi_select": False,
            },
            {
                "question": "Pick many?",
                "header": "Many",
                "options": [
                    {"label": "X", "description": "Option X"},
                    {"label": "Y", "description": "Option Y"},
                ],
                "multi_select": True,
            },
        ]
    }

    async def missing_answer(params: dict[str, object]) -> dict[str, object]:
        return {"answers": [{"question_index": 0, "selected_labels": ["A"]}]}

    async def unknown_label(params: dict[str, object]) -> dict[str, object]:
        return {
            "answers": [
                {"question_index": 0, "selected_labels": ["A"]},
                {"question_index": 1, "selected_labels": ["Z"]},
            ]
        }

    async def invalid_single_select(params: dict[str, object]) -> dict[str, object]:
        return {
            "answers": [
                {"question_index": 0, "selected_labels": ["A", "B"]},
                {"question_index": 1, "selected_labels": ["X"]},
            ]
        }

    async def invalid_multi_select(params: dict[str, object]) -> dict[str, object]:
        return {
            "answers": [
                {"question_index": 0, "selected_labels": ["A"]},
                {"question_index": 1, "selected_labels": []},
            ]
        }

    with pytest.raises(ValueError, match=r"Expected 2 answers, got 1"):
        await AskUserQuestionTool(missing_answer).invoke(params)

    with pytest.raises(ValueError, match=r"Unknown label 'Z' for question_index 1"):
        await AskUserQuestionTool(unknown_label).invoke(params)

    with pytest.raises(ValueError, match=r"Single-select question 0 requires exactly one selection"):
        await AskUserQuestionTool(invalid_single_select).invoke(params)

    with pytest.raises(ValueError, match=r"Multi-select question 1 requires at least one selection"):
        await AskUserQuestionTool(invalid_multi_select).invoke(params)


class ValidatedEchoTool:
    name = "validated_echo"
    description = "Echo validated input"
    input_schema = {
        "type": "object",
        "properties": {
            "value": {"type": "string"},
            "count": {"type": "integer"},
            "items": {
                "type": "array",
                "items": {
                    "type": "object",
                    "properties": {
                        "name": {"type": "string"},
                    },
                    "required": ["name"],
                },
            },
        },
        "required": ["value"],
    }

    async def invoke(self, tool_input: dict[str, object]) -> dict[str, object]:
        return ok_tool_result("validated", tool_input)


@pytest.mark.asyncio
async def test_tool_registry_invoke_validates_input_before_tool_execution():
    registry = ToolRegistry([ValidatedEchoTool()])

    result = await registry.invoke(
        "validated_echo",
        {"value": "hello", "count": 2, "items": [{"name": "first"}]},
    )

    assert result == ok_tool_result(
        "validated",
        {"value": "hello", "count": 2, "items": [{"name": "first"}]},
    )


@pytest.mark.asyncio
async def test_tool_registry_invoke_rejects_missing_required_or_wrong_types():
    registry = ToolRegistry([ValidatedEchoTool()])

    with pytest.raises(ToolInputValidationError, match=r"Missing required field: input.value"):
        await registry.invoke("validated_echo", {})

    with pytest.raises(ToolInputValidationError, match=r"input.value must be a string"):
        await registry.invoke("validated_echo", {"value": 1})

    with pytest.raises(ToolInputValidationError, match=r"input.count must be an integer"):
        await registry.invoke("validated_echo", {"value": "x", "count": "1"})


@pytest.mark.asyncio
async def test_tool_registry_invoke_validates_nested_array_object_schemas():
    registry = ToolRegistry([ValidatedEchoTool()])

    with pytest.raises(ToolInputValidationError, match=r"input.items\[0\].name must be a string"):
        await registry.invoke(
            "validated_echo",
            {"value": "x", "items": [{"name": 1}]},
        )


@pytest.mark.asyncio
async def test_validate_tool_input_supports_nested_ask_user_question_schema():
    async def callback(params: dict[str, object]) -> dict[str, object]:
        return {"answers": [{"question_index": 0, "selected_labels": ["A"]}]}

    tool = AskUserQuestionTool(callback)

    validate_tool_input(
        tool.input_schema,
        {
            "questions": [
                {
                    "question": "Pick one?",
                    "header": "Choice",
                    "options": [
                        {"label": "A", "description": "Option A"},
                        {"label": "B", "description": "Option B"},
                    ],
                    "multi_select": False,
                }
            ]
        },
    )

    with pytest.raises(ToolInputValidationError, match=r"input.questions\[0\].options\[0\].label must be a string"):
        validate_tool_input(
            tool.input_schema,
            {
                "questions": [
                    {
                        "question": "Pick one?",
                        "header": "Choice",
                        "options": [
                            {"label": 1, "description": "Option A"},
                            {"label": "B", "description": "Option B"},
                        ],
                        "multi_select": False,
                    }
                ]
            },
        )


@pytest.mark.asyncio
async def test_error_and_ok_tool_result_helpers_return_expected_shapes():
    assert ok_tool_result("done", {"value": 1}) == {
        "ok": True,
        "summary": "done",
        "data": {"value": 1},
    }
    assert error_tool_result("failed", code="BAD", details={"field": "value"}) == {
        "ok": False,
        "summary": "failed",
        "error": "failed",
        "code": "BAD",
        "details": {"field": "value"},
    }


def test_tool_helpers_expose_canonical_definition():
    read_tool = ReadFileTool()

    assert get_tool_parameters(read_tool) == read_tool.input_schema
    assert get_tool_definition(read_tool) == ToolDefinition(
        name="read_file",
        description="Read a file from disk",
        parameters=read_tool.input_schema,
    )



def test_tool_registry_returns_registered_tools_by_name():
    read_tool = ReadFileTool()
    write_tool = WriteFileTool()
    str_replace_tool = StrReplaceTool()
    apply_patch_tool = ApplyPatchTool()
    file_info_tool = FileInfoTool()
    mkdir_tool = MkdirTool()
    move_path_tool = MovePathTool()

    async def ask_callback(params: dict[str, object]) -> dict[str, object]:
        return {"answers": [{"question_index": 0, "selected_labels": ["A"]}]}

    ask_user_question_tool = AskUserQuestionTool(ask_callback)
    registry = ToolRegistry(
        [
            read_tool,
            write_tool,
            str_replace_tool,
            apply_patch_tool,
            file_info_tool,
            mkdir_tool,
            move_path_tool,
            ask_user_question_tool,
        ]
    )

    assert registry.get("read_file") is read_tool
    assert registry.get("write_file") is write_tool
    assert registry.get("str_replace") is str_replace_tool
    assert registry.get("apply_patch") is apply_patch_tool
    assert registry.get("file_info") is file_info_tool
    assert registry.get("mkdir") is mkdir_tool
    assert registry.get("move_path") is move_path_tool
    assert registry.get("ask_user_question") is ask_user_question_tool
    assert registry.all() == [
        read_tool,
        write_tool,
        str_replace_tool,
        apply_patch_tool,
        file_info_tool,
        mkdir_tool,
        move_path_tool,
        ask_user_question_tool,
    ]
    assert registry.definitions()[0] == ToolDefinition(
        name="read_file",
        description="Read a file from disk",
        parameters=read_tool.input_schema,
    )


def test_tool_registry_rejects_duplicate_names():
    with pytest.raises(ValueError, match="Duplicate tool registered: read_file"):
        ToolRegistry([ReadFileTool(), ReadFileTool()])


def test_tool_registry_raises_for_missing_tools():
    registry = ToolRegistry([ReadFileTool()])

    with pytest.raises(ValueError, match="Tool not found: write_file"):
        registry.get("write_file")
