from dataclasses import dataclass, field

from agent_flow.domain.story import APPROVED, UserStory, next_story_number, story_id
from agent_flow.domain.story_run import Flow, RunStatus, StoryRun


class StoryNotFound(Exception):
    def __init__(self, story_id: str):
        super().__init__(f"{story_id} is not in the backlog")


class NoBacklog(Exception):
    def __init__(self):
        super().__init__("There is no backlog yet: generate it first")


class BacklogExists(Exception):
    def __init__(self):
        super().__init__("The backlog already exists: add or refine its stories")


class RunInProgress(Exception):
    def __init__(self):
        super().__init__("The backlog already has an open run: finish it or abandon it first")


class NoRun(Exception):
    def __init__(self):
        super().__init__("The backlog has no run")


class NoKickoff(Exception):
    def __init__(self, before: str = "planning a sprint"):
        super().__init__(f"The kickoff is not done: generate the backlog and finish it before {before}")


@dataclass
class Backlog:
    """The user stories written for one instruction and its context, and the runs that wrote them.

    The Product Goal is the objective the stories work toward; it is empty until the human approves one.
    Each group has one backlog, kept in its own database.
    """

    id: str
    instruction: str
    context: str
    stories: list[UserStory] = field(default_factory=list)
    runs: list[StoryRun] = field(default_factory=list)
    product_goal: str = ""

    def generate_again(self, instruction: str, context: str) -> None:
        """Take a new instruction and context when no run has saved anything yet.

        An abandoned generate leaves the backlog without stories and without a product goal,
        so it can be generated again; a backlog with saved stories or a finished run cannot.
        """
        if not self.runs or self.stories or self.finished_runs():
            raise BacklogExists()
        self.instruction = instruction
        self.context = context

    def start_run(self, run_id: str, flow: Flow, machine: str) -> StoryRun:
        """One open run at a time: it must finish or be abandoned before the next one starts."""
        if self.runs and self.current_run().is_open():
            raise RunInProgress()
        run = StoryRun(run_id, self.id, flow, machine)
        self.runs.append(run)
        return run

    def current_run(self) -> StoryRun:
        if not self.runs:
            raise NoRun()
        return self.runs[-1]

    def finished_runs(self) -> list[StoryRun]:
        """The runs that saved their stories, in order; the abandoned and the open ones are left out."""
        return [run for run in self.runs if run.status == RunStatus.FINISHED]

    def kickoff_done(self) -> bool:
        """The kickoff is done once a generate run finished: its Product Goal was approved and its stories saved."""
        return any(run.flow == Flow.GENERATE for run in self.finished_runs())

    def story(self, story_id: str) -> UserStory:
        for story in self.stories:
            if story["id"] == story_id:
                return story
        raise StoryNotFound(story_id)

    def untracked(self) -> list[UserStory]:
        """The approved stories that are not in the story tracker yet."""
        return [story for story in self.stories if story["status"] == APPROVED and not story["tracker_key"]]

    def add(self, story: UserStory) -> UserStory:
        """Add a new story as the last one and return it with the id the backlog gives it."""
        story = {**story, "id": story_id(next_story_number(self.stories))}
        self.stories.append(story)
        return story

    def apply_refinement(self, refined: UserStory) -> bool:
        """Replace the story with its refined version if the human approved it. Return False if it was discarded.

        A refinement that is not approved (rejected, or it needs human validation) is discarded:
        the previous version stays. The tracker key stays the backlog's, not the one the run started with.
        """
        if refined["status"] != APPROVED:
            return False
        stored = self.story(refined["id"])
        self._replace({**refined, "tracker_key": stored["tracker_key"]})
        return True

    def mark_tracked(self, story_id: str, tracker_key: str) -> None:
        self._replace({**self.story(story_id), "tracker_key": tracker_key})

    def _replace(self, new: UserStory) -> None:
        old = self.story(new["id"])
        self.stories[self.stories.index(old)] = new
