import json
from pathlib import Path

from agent_flow.application.ports import Questionnaires
from agent_flow.domain.survey import (
    InvalidQuestionnaire,
    Option,
    Questionnaire,
    QuestionType,
    SurveyFlow,
    SurveyQuestion,
)

QUESTIONNAIRES_FILE = Path(__file__).with_name("questionnaires.json")

FLOW_FIELDS = {"scale", "questions", "instruction"}
QUESTION_FIELDS = {"id", "type", "text", "required", "not_applicable", "scale", "scale_start", "options", "section"}
OPTION_FIELDS = {"id", "text"}
# The fields only one type of question can have.
FIELDS_OF_ONE_TYPE = {
    "required": QuestionType.OPEN,
    "not_applicable": QuestionType.LIKERT,
    "scale": QuestionType.LIKERT,
    "scale_start": QuestionType.LIKERT,
    "options": QuestionType.MULTIPLE,
}


class JsonQuestionnaires(Questionnaires):
    """The questionnaires of a JSON file, read and checked once, when created."""

    def __init__(self, path: Path = QUESTIONNAIRES_FILE):
        try:
            self._questionnaires = parse_questionnaires(_read(Path(path)))
        except InvalidQuestionnaire as error:
            raise InvalidQuestionnaire(f"{path}: {error}") from error

    def get(self, flow):
        return self._questionnaires[flow]


def parse_questionnaires(data: object) -> dict[SurveyFlow, Questionnaire]:
    """One questionnaire per flow; raise InvalidQuestionnaire saying what is wrong and in which flow."""
    if not isinstance(data, dict):
        raise InvalidQuestionnaire("The file must be an object with one questionnaire per flow")
    missing = [flow.value for flow in SurveyFlow if flow.value not in data]
    if missing:
        raise InvalidQuestionnaire("Missing flows: " + ", ".join(missing))
    unknown = [name for name in data if name not in {flow.value for flow in SurveyFlow}]
    if unknown:
        raise InvalidQuestionnaire("Unknown flows: " + ", ".join(unknown))
    questionnaires = {}
    for flow in SurveyFlow:
        try:
            questionnaires[flow] = _questionnaire(data[flow.value])
        except InvalidQuestionnaire as error:
            raise InvalidQuestionnaire(f"{flow}: {error}") from error
    return questionnaires


def _read(path: Path) -> object:
    try:
        return json.loads(path.read_text(encoding="utf-8-sig"), object_pairs_hook=_unique_keys)
    except OSError as error:
        raise InvalidQuestionnaire(f"cannot be read ({error.strerror})") from error
    except UnicodeDecodeError as error:
        raise InvalidQuestionnaire("is not UTF-8 text: save it as UTF-8") from error
    except json.JSONDecodeError as error:
        raise InvalidQuestionnaire(f"is not valid JSON ({error})") from error


def _unique_keys(pairs: list[tuple[str, object]]) -> dict:
    """A JSON object; a repeated key would silently keep only its last value."""
    keys = [key for key, _ in pairs]
    for key in keys:
        if keys.count(key) > 1:
            raise InvalidQuestionnaire(f"the key {key} is repeated")
    return dict(pairs)


def _questionnaire(data: object) -> Questionnaire:
    if not isinstance(data, dict):
        raise InvalidQuestionnaire("must be an object with a scale and questions")
    _check_fields(data, FLOW_FIELDS, "the questionnaire")
    scale = data.get("scale")
    if not isinstance(scale, list) or not all(isinstance(label, str) for label in scale):
        raise InvalidQuestionnaire("the scale must be a list of labels")
    questions = data.get("questions")
    if not isinstance(questions, list):
        raise InvalidQuestionnaire("the questions must be a list")
    instruction = data.get("instruction")
    if instruction is not None and not isinstance(instruction, str):
        raise InvalidQuestionnaire("the instruction must be a text")
    return Questionnaire(tuple(scale), tuple(_question(question) for question in questions), instruction)


def _question(data: object) -> SurveyQuestion:
    if not isinstance(data, dict):
        raise InvalidQuestionnaire("each question must be an object with an id, a type and a text")
    _check_fields(data, QUESTION_FIELDS, "a question")
    for field in ("id", "type", "text"):
        if not isinstance(data.get(field), str):
            raise InvalidQuestionnaire(f"each question needs a text in {field}")
    try:
        question_type = QuestionType(data["type"])
    except ValueError:
        raise InvalidQuestionnaire(
            f"question {data['id']}: unknown type {data['type']!r} (likert, open or multiple)"
        ) from None
    try:
        return SurveyQuestion(data["id"], question_type, data["text"], **_fields_of_the_type(data, question_type))
    except InvalidQuestionnaire as error:
        raise InvalidQuestionnaire(f"question {data['id']}: {error}") from error


def _fields_of_the_type(data: dict, question_type: QuestionType) -> dict:
    """The optional fields of SurveyQuestion, with the shape the file must give them."""
    for field, only_type in FIELDS_OF_ONE_TYPE.items():
        if field in data and question_type != only_type:
            raise InvalidQuestionnaire(f"{field} is only for {only_type} questions")
    for field in ("required", "not_applicable"):
        if field in data and not isinstance(data[field], bool):
            raise InvalidQuestionnaire(f"{field} must be true or false")
    if "section" in data and not isinstance(data["section"], str):
        raise InvalidQuestionnaire("section must be a text")
    fields = {
        "required": question_type != QuestionType.OPEN or data.get("required", False),
        "not_applicable": data.get("not_applicable", False),
        "section": data.get("section"),
    }
    if "scale" in data:
        if not isinstance(data["scale"], list) or not all(isinstance(label, str) for label in data["scale"]):
            raise InvalidQuestionnaire("scale must be a list of labels")
        fields["scale"] = tuple(data["scale"])
    if "scale_start" in data:
        start = data["scale_start"]
        if "scale" not in data:
            raise InvalidQuestionnaire("scale_start needs the question to have its own scale")
        if isinstance(start, bool) or not isinstance(start, int):
            raise InvalidQuestionnaire("scale_start must be a whole number")
        fields["scale_start"] = start
    if question_type == QuestionType.MULTIPLE:
        fields["options"] = _options(data.get("options"))
    return fields


def _options(data: object) -> tuple[Option, ...]:
    if not isinstance(data, list) or not all(isinstance(option, dict) for option in data):
        raise InvalidQuestionnaire("options must be a list of objects with an id and a text")
    for option in data:
        _check_fields(option, OPTION_FIELDS, "an option")
        if not isinstance(option.get("id"), str) or not isinstance(option.get("text"), str):
            raise InvalidQuestionnaire("each option needs a text in id and in text")
    return tuple(Option(option["id"], option["text"]) for option in data)


def _check_fields(data: dict, allowed: set[str], what: str) -> None:
    unknown = sorted(set(data) - allowed)
    if unknown:
        raise InvalidQuestionnaire(f"unknown fields in {what}: " + ", ".join(unknown))
