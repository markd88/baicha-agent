from pathlib import Path

import yaml

from agent.skills.types import SkillDefinition


class SkillFrontmatterError(ValueError):
    pass


def read_skill_frontmatter(path: str) -> SkillDefinition:
    skill_path = Path(path).expanduser().resolve()
    if not skill_path.is_file():
        raise SkillFrontmatterError(f"File {skill_path} does not exist")

    content = skill_path.read_text()
    frontmatter = _extract_frontmatter(content)
    parsed = yaml.safe_load(frontmatter)
    if not isinstance(parsed, dict):
        raise SkillFrontmatterError(f"Skill {skill_path} frontmatter must be an object")

    name = parsed.get("name")
    description = parsed.get("description")
    if not isinstance(name, str) or not name.strip():
        raise SkillFrontmatterError(f"Skill {skill_path} frontmatter requires string 'name'")
    if not isinstance(description, str) or not description.strip():
        raise SkillFrontmatterError(f"Skill {skill_path} frontmatter requires string 'description'")

    return SkillDefinition(name=name, description=description, path=str(skill_path))


def _extract_frontmatter(content: str) -> str:
    if not content.startswith("---\n"):
        raise SkillFrontmatterError("Skill file requires YAML frontmatter")

    parts = content.split("\n---\n", 1)
    if len(parts) != 2:
        raise SkillFrontmatterError("Skill file requires closing YAML frontmatter delimiter")

    return parts[0][4:]
