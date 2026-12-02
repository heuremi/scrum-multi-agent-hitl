from pydantic import BaseModel, model_validator

from agent_flow.domain.question import Answer, Reply


class AnswerRequest(BaseModel):
    """A text in answer, or, when the run asked with options, one answer per question in answers, in order."""

    answer: str | None = None
    answers: list[Answer] | None = None

    @model_validator(mode="after")
    def one_reply(self) -> "AnswerRequest":
        if (self.answer is None) == (self.answers is None):
            raise ValueError("send either answer or answers")
        return self

    def reply(self) -> Reply:
        return self.answer if self.answers is None else self.answers
