"""What the Product Owner answers, as validated schemas.

The agent passes them as response_format: the docstrings and the Field descriptions
are what the model reads, and a validation error goes back to the model to fix it.
"""

from pydantic import BaseModel, Field, field_validator


class Analysis(BaseModel):
    """Questions for the human before writing the stories."""

    questions: list[str] = Field(description="One question per missing piece of information. Empty when the context is enough.")


class DraftAnswer(BaseModel):
    """One user story written by the Product Owner."""

    as_a: str = Field(description="The user role, for example 'student'.")
    i_want: str = Field(description="What the user wants to do.")
    so_that: str = Field(description="Why the user wants it.")
    acceptance_criteria: list[str] = Field(description="Testable conditions. At least one.")
    source: str = Field(
        description="The exact sentences from the context or the human's answers that support the story."
    )
    open_questions: list[str] = Field(description="Doubts about this story that the human must answer.")

    @field_validator("as_a", "i_want", "so_that", "source")
    @classmethod
    def not_blank(cls, value: str) -> str:
        if value.strip() == "":
            raise ValueError("must not be empty")
        return value.strip()

    @field_validator("acceptance_criteria")
    @classmethod
    def has_criteria(cls, value: list[str]) -> list[str]:
        criteria = [criterion.strip() for criterion in value if criterion.strip() != ""]
        if not criteria:
            raise ValueError("write at least one acceptance criterion")
        return criteria


class Generation(BaseModel):
    """The user stories written from the context."""

    stories: list[DraftAnswer] = Field(description="The user stories, one per user need.")


class ProductGoalAnswer(BaseModel):
    """The Product Goal."""

    goal: str = Field(description="One or two sentences: the future state of the product that the team works toward.")

    @field_validator("goal")
    @classmethod
    def goal_not_blank(cls, value: str) -> str:
        if value.strip() == "":
            raise ValueError("must not be empty")
        return value.strip()


class SprintGoalAnswer(BaseModel):
    """The sprint goal."""

    goal: str = Field(description="One or two sentences: the single outcome this sprint gives the users.")

    @field_validator("goal")
    @classmethod
    def goal_not_blank(cls, value: str) -> str:
        if value.strip() == "":
            raise ValueError("must not be empty")
        return value.strip()


class CandidatesAnswer(BaseModel):
    """The backlog stories that serve the sprint goal."""

    candidates: list[str] = Field(description="Keys of the backlog stories that serve the goal, in backlog order.")

    @field_validator("candidates")
    @classmethod
    def has_candidates(cls, value: list[str]) -> list[str]:
        keys = [key.strip() for key in value if key.strip() != ""]
        if not keys:
            raise ValueError("choose at least one story")
        return keys


class PublishedStory(BaseModel):
    """One story that is in Jira now."""

    id: str = Field(description="The id of the story, for example US-1.")
    key: str = Field(description="The key the story has in Jira, for example SCRUM-12.")

    @field_validator("id", "key")
    @classmethod
    def id_and_key_not_blank(cls, value: str) -> str:
        if value.strip() == "":
            raise ValueError("must not be empty")
        return value.strip()


class PublishAnswer(BaseModel):
    """The stories you published, each with its key in Jira."""

    stories: list[PublishedStory] = Field(
        description="Every story that is in Jira now. Leave out the ones you could not publish."
    )
