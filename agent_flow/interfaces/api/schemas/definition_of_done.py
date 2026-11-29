from pydantic import BaseModel


class DefinitionOfDoneResponse(BaseModel):
    """The Definition of Done as written in its file, in Markdown, for the frontend to render."""

    markdown: str
