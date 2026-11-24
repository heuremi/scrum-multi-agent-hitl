from dataclasses import dataclass, field

from agent_flow.domain.story import APPROVED, REJECTED, UserStory, story_id


class StoryNotFound(Exception):
    def __init__(self, story_id: str):
        super().__init__(f"{story_id} is not in the backlog")


class BacklogNotFound(Exception):
    def __init__(self, backlog_id: str):
        super().__init__(f"There is no backlog {backlog_id}")


@dataclass
class Backlog:
    """The user stories written for one instruction and its context."""

    id: str
    instruction: str
    context: str
    stories: list[UserStory] = field(default_factory=list)

    def story(self, story_id: str) -> UserStory:
        for story in self.stories:
            if story["id"] == story_id:
                return story
        raise StoryNotFound(story_id)

    def approved(self) -> list[UserStory]:
        return [story for story in self.stories if story["status"] == APPROVED]

    def next_number(self) -> int:
        """The number of the next new story (US-<number>)."""
        return len(self.stories) + 1

    def add(self, story: UserStory) -> UserStory:
        """Add a new story as the last one and return it with its final id.

        The id changes if another story took its number meanwhile (two people adding at once).
        """
        story = {**story, "id": story_id(self.next_number())}
        self.stories.append(story)
        return story

    def apply_refinement(self, refined: UserStory) -> bool:
        """Replace the story with its refined version. Return False if it was discarded.

        A rejected refinement is discarded: the previous version stays.
        """
        if refined["status"] == REJECTED:
            return False
        self._replace(refined)
        return True

    def mark_tracked(self, story_id: str, tracker_key: str) -> None:
        self._replace({**self.story(story_id), "tracker_key": tracker_key})

    def _replace(self, new: UserStory) -> None:
        old = self.story(new["id"])
        self.stories[self.stories.index(old)] = new
