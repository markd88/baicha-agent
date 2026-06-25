from pathlib import Path

from agent.agent_middleware import AgentRunContextPatch, ModelContextPatch
from agent.skills.list_skills import list_skills


def create_skills_middleware(skills_dirs: list[str] | None = None) -> object:
    roots = skills_dirs or [str(Path.cwd() / "skills")]

    class SkillsMiddleware:
        async def before_agent_run(self, context) -> AgentRunContextPatch:
            return AgentRunContextPatch(available_skills=list_skills(roots))

        async def before_model(self, context) -> ModelContextPatch | None:
            available_skills = context.run_context.available_skills
            if not available_skills:
                return None

            requested_skill = None
            if context.run_context.requested_skill_name:
                requested_skill = next(
                    (
                        skill
                        for skill in available_skills
                        if skill.name.lower() == context.run_context.requested_skill_name.lower()
                    ),
                    None,
                )

            skills_xml = "\n".join(
                f'<skill name="{skill.name}" path="{skill.path}">\n{skill.description}\n</skill>'
                for skill in available_skills
            )

            explicit_skill_block = ""
            if requested_skill is not None:
                explicit_skill_block = (
                    "<explicit_skill_invocation>\n"
                    f'The user explicitly selected the skill "{requested_skill.name}".\n'
                    f'You must read the matching skill file at "{requested_skill.path}" before answering.\n'
                    "</explicit_skill_invocation>\n\n"
                )

            injected_prompt = (
                context.model_context.prompt
                + "\n\n<skill_system>\n<instructions>\n"
                + "You have access to skills that provide optimized workflows for specific tasks.\n"
                + "When a user query matches a skill, immediately call `read_file` on the skill path below.\n"
                + "If an explicit requested skill is provided, load that skill first.\n"
                + "Read and follow the skill instructions precisely.\n"
                + "</instructions>\n\n"
                + explicit_skill_block
                + "<skills>\n"
                + skills_xml
                + "\n</skills>\n</skill_system>"
            )
            return ModelContextPatch(prompt=injected_prompt)

    return SkillsMiddleware()
