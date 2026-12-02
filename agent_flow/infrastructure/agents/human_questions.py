"""The questions an agent asks the human, as the models validate them."""

from pydantic import BaseModel, Field, field_validator, model_validator

from agent_flow.domain.question import MAX_HEADER, MAX_OPTIONS, MAX_QUESTIONS_PER_CALL, MIN_OPTIONS


class QuestionOption(BaseModel):
    label: str = Field(description="The answer in 1 to 5 words.")
    description: str = Field(description="What choosing it means, in one short sentence.")


class HumanQuestion(BaseModel):
    header: str = Field(
        max_length=MAX_HEADER, description=f"The topic in at most {MAX_HEADER} characters, for example 'Users'."
    )
    question: str = Field(description="One concrete question, answerable in one or two sentences.")
    options: list[QuestionOption] = Field(
        default_factory=list,
        description=(
            f"{MIN_OPTIONS} to {MAX_OPTIONS} likely answers, taken from the context or from common choices;"
            " none when you cannot foresee them. Never add 'other' or 'I don't know': the human always has both."
        ),
    )
    multi_select: bool = Field(default=False, description="True when the human may choose several options.")

    @field_validator("header", "question")
    @classmethod
    def not_blank(cls, value: str) -> str:
        if value.strip() == "":
            raise ValueError("must not be empty")
        return value.strip()

    @model_validator(mode="after")
    def options_fit(self) -> "HumanQuestion":
        if self.options and not MIN_OPTIONS <= len(self.options) <= MAX_OPTIONS:
            raise ValueError(f"give {MIN_OPTIONS} to {MAX_OPTIONS} options, or none")
        labels = [option.label.strip().casefold() for option in self.options]
        if len(set(labels)) < len(labels):
            raise ValueError("give options with different labels")
        return self


class AskHumanInput(BaseModel):
    questions: list[HumanQuestion] = Field(
        min_length=1,
        max_length=MAX_QUESTIONS_PER_CALL,
        description=f"1 to {MAX_QUESTIONS_PER_CALL} questions, asked together.",
    )
