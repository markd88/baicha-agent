from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class RuntimeContext:
    cwd: Path
    skills_dirs: list[str]


def resolve_runtime_context(
    *,
    cwd: str | Path | None = None,
    skills_dirs: list[str] | None = None,
) -> RuntimeContext:
    cwd_path = Path.cwd() if cwd is None else Path(cwd)
    resolved_cwd = cwd_path.resolve()
    resolved_skills_dirs = skills_dirs or [str((resolved_cwd / ".agents" / "skills").resolve())]
    return RuntimeContext(cwd=resolved_cwd, skills_dirs=resolved_skills_dirs)
