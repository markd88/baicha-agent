import json
from collections.abc import Awaitable, Callable

from foundation.tools import ToolInput

AskUserQuestionCallback = Callable[[ToolInput], Awaitable[ToolInput]]


class AskUserQuestionTool:
    name = "ask_user_question"
    description = "Ask the user one or more independent questions with fixed choices."
    input_schema = {
        "type": "object",
        "properties": {
            "questions": {
                "type": "array",
                "items": {
                    "type": "object",
                    "properties": {
                        "question": {"type": "string"},
                        "header": {"type": "string"},
                        "options": {
                            "type": "array",
                            "items": {
                                "type": "object",
                                "properties": {
                                    "label": {"type": "string"},
                                    "description": {"type": "string"},
                                    "preview": {"type": "string"},
                                },
                                "required": ["label", "description"],
                            },
                        },
                        "multi_select": {"type": "boolean"},
                    },
                    "required": ["question", "header", "options", "multi_select"],
                },
            }
        },
        "required": ["questions"],
    }

    def __init__(self, callback: AskUserQuestionCallback):
        self._callback = callback

    async def invoke(self, tool_input: ToolInput) -> str:
        params = validate_params(tool_input)
        result = await self._callback(params)
        validate_result(params, result)
        return json.dumps(result)


def validate_params(tool_input: ToolInput) -> ToolInput:
    questions = tool_input.get("questions")
    if not isinstance(questions, list):
        raise ValueError("`questions` must be a list.")
    if not 1 <= len(questions) <= 4:
        raise ValueError("`questions` must contain between 1 and 4 items.")

    normalized_questions: list[ToolInput] = []
    for question_index, question in enumerate(questions):
        if not isinstance(question, dict):
            raise ValueError(f"Question at index {question_index} must be an object.")

        header = question.get("header")
        if not isinstance(header, str) or not header:
            raise ValueError(f"Question at index {question_index} must include a non-empty `header`.")
        if len(header) > 12:
            raise ValueError(f"Question at index {question_index} has `header` longer than 12 characters.")

        question_text = question.get("question")
        if not isinstance(question_text, str) or not question_text:
            raise ValueError(f"Question at index {question_index} must include a non-empty `question`.")

        multi_select = question.get("multi_select")
        if not isinstance(multi_select, bool):
            raise ValueError(f"Question at index {question_index} must include boolean `multi_select`.")

        options = question.get("options")
        if not isinstance(options, list):
            raise ValueError(f"Question at index {question_index} must include an `options` list.")
        if not 2 <= len(options) <= 4:
            raise ValueError(f"Question at index {question_index} must have between 2 and 4 options.")

        normalized_options: list[ToolInput] = []
        for option_index, option in enumerate(options):
            if not isinstance(option, dict):
                raise ValueError(
                    f"Option {option_index} for question {question_index} must be an object."
                )

            label = option.get("label")
            description = option.get("description")
            preview = option.get("preview")

            if not isinstance(label, str) or not label:
                raise ValueError(
                    f"Option {option_index} for question {question_index} must include a non-empty `label`."
                )
            if not isinstance(description, str) or not description:
                raise ValueError(
                    f"Option {option_index} for question {question_index} must include a non-empty `description`."
                )
            if preview is not None and not isinstance(preview, str):
                raise ValueError(
                    f"Option {option_index} for question {question_index} has invalid `preview`."
                )

            normalized_option = {
                "label": label,
                "description": description,
            }
            if preview is not None:
                normalized_option["preview"] = preview
            normalized_options.append(normalized_option)

        normalized_questions.append(
            {
                "question": question_text,
                "header": header,
                "options": normalized_options,
                "multi_select": multi_select,
            }
        )

    return {"questions": normalized_questions}


def validate_result(params: ToolInput, result: ToolInput) -> None:
    answers = result.get("answers") if isinstance(result, dict) else None
    if not isinstance(answers, list):
        raise ValueError("`answers` must be a list.")

    questions = params["questions"]
    if len(answers) != len(questions):
        raise ValueError(f"Expected {len(questions)} answers, got {len(answers)}.")

    answers_by_index: dict[int, ToolInput] = {}
    for answer in answers:
        if not isinstance(answer, dict):
            raise ValueError("Each answer must be an object.")

        question_index = answer.get("question_index")
        selected_labels = answer.get("selected_labels")
        if not isinstance(question_index, int):
            raise ValueError("Each answer must include integer `question_index`.")
        if not isinstance(selected_labels, list) or not all(isinstance(label, str) for label in selected_labels):
            raise ValueError(
                f"Answer for question {question_index} must include string `selected_labels`."
            )
        answers_by_index[question_index] = answer

    for question_index, question in enumerate(questions):
        answer = answers_by_index.get(question_index)
        if answer is None:
            raise ValueError(f"Missing answer for question_index {question_index}.")

        selected_labels = answer["selected_labels"]
        option_labels = {option["label"] for option in question["options"]}
        for label in selected_labels:
            if label not in option_labels:
                raise ValueError(
                    f"Unknown label {label!r} for question_index {question_index}."
                )

        if question["multi_select"]:
            if len(selected_labels) < 1:
                raise ValueError(
                    f"Multi-select question {question_index} requires at least one selection."
                )
        elif len(selected_labels) != 1:
            raise ValueError(
                f"Single-select question {question_index} requires exactly one selection."
            )
