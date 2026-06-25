from pathlib import Path

from agent.skills.skill_reader import read_skill_frontmatter
from agent.skills.types import SkillDefinition


def list_skills(skills_dirs: list[str] | None = None) -> list[SkillDefinition]:
    roots = skills_dirs or [str(Path.cwd() / "skills")]
    skills: list[SkillDefinition] = []
    seen_skill_files: set[str] = set()

    for root in roots:
        skills_dir = Path(root).expanduser()
        if not skills_dir.exists() or not skills_dir.is_dir():
            continue

        try:
            entries = list(skills_dir.iterdir())
        except OSError:
            continue

        for entry in entries:
            if not entry.is_dir():
                continue

            skill_file = entry / "SKILL.md"
            if not skill_file.exists() or not skill_file.is_file():
                continue

            resolved_path = str(skill_file.resolve())
            if resolved_path in seen_skill_files:
                continue

            seen_skill_files.add(resolved_path)
            skills.append(read_skill_frontmatter(resolved_path))

    return skills
