from dataclasses import dataclass, field

from agent_flow.domain.story import UserStory


@dataclass(frozen=True)
class PoContext:
    """What the tools read during one agent call.

    The flow fills it when it calls the agent. The model never sees it directly:
    it only reads it through the tools. What the model always needs (the task, the story
    being refined) goes in the message instead.
    """

    document: str
    approved: list[UserStory] = field(default_factory=list)
