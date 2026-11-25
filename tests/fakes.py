from agent_flow.application.ports import (
    ChatModel,
    Developer,
    DevelopmentWorkflow,
    Finished,
    PlanningWorkflow,
    ProductBacklog,
    ProductOwner,
    StoriesReviewed,
    StoryTracker,
    StoryTrackerError,
    StoryWorkflow,
    WaitingForAnswer,
    Workdir,
)
from agent_flow.domain.agent_run import AgentResult


class FakeDeveloper(Developer):
    """estimates and breakdowns are the scripted outputs of estimate and break_down, used in order."""

    def __init__(self, fail_once=None, estimates=(), breakdowns=()):
        self.calls = []
        self.fail_once = fail_once  # name of a method that raises the first time it is called
        self.estimates = list(estimates)
        self.breakdowns = list(breakdowns)

    def _result(self, output):
        return AgentResult(success=True, output=output, session="developer-session", model="fake-model")

    def _maybe_fail(self, method):
        if self.fail_once == method:
            self.fail_once = None
            raise RuntimeError(f"{method} failed")

    def prepare_repo(self, task, feedback="", session=None):
        self.calls.append(("prepare_repo", task, feedback))
        return self._result("Repository prepared.")

    def plan(self, task, feedback="", session=None):
        self.calls.append(("plan", task, feedback))
        self._maybe_fail("plan")
        return self._result("The plan.")

    def code(self, task, feedback="", session=None):
        self.calls.append(("code", task, feedback))
        return self._result("The code.")

    def commit(self, session=None):
        self.calls.append(("commit",))
        return self._result("Committed.")

    def estimate(self, goal, candidates, capacity, feedback="", session=None):
        self.calls.append(("estimate", goal, [item["key"] for item in candidates], capacity, feedback, session))
        return self._scripted(self.estimates.pop(0))

    def break_down(self, story, story_points, feedback="", session=None):
        self.calls.append(("break_down", story["key"], story_points, feedback, session))
        return self._scripted(self.breakdowns.pop(0))

    def _scripted(self, output):
        """An AgentResult is returned as it is; a string is a successful output."""
        return output if isinstance(output, AgentResult) else self._result(output)


class FakeChatModel(ChatModel):
    """Returns the scripted answers in order, then the default answer."""

    def __init__(self, answers=(), default=None):
        self.answers = list(answers)
        self.default = default
        self.questions = []

    def ask(self, system, user):
        self.questions.append((system, user))
        if self.answers:
            return self.answers.pop(0)
        if self.default is None:
            raise AssertionError("FakeChatModel has no answer left")
        return self.default


class FakeProductOwner(ProductOwner):
    """Returns the scripted answers; refined and added drafts, goals and candidate lists are used in order."""

    def __init__(self, questions=(), stories=(), refined=(), added=(), goals=(), candidates=()):
        self.questions = list(questions)
        self.stories = list(stories)
        self.refined = list(refined)
        self.added = list(added)
        self.goals = list(goals)
        self.candidate_lists = list(candidates)
        self.calls = []

    def analyze_context(self, instruction, context):
        self.calls.append(("analyze_context",))
        return self.questions

    def generate_stories(self, instruction, context):
        self.calls.append(("generate_stories",))
        return self.stories

    def refine_story(self, instruction, context, story, approved, new_answers, new_feedback):
        self.calls.append(("refine_story", story["id"], new_answers, new_feedback))
        self.approved_seen = approved
        return self.refined.pop(0)

    def add_story(self, instruction, context, approved, request):
        self.calls.append(("add_story", request))
        return self.added.pop(0)

    def propose_goal(self, backlog, capacity, previous, feedback):
        self.calls.append(("propose_goal", capacity, previous, feedback))
        return self.goals.pop(0)

    def propose_candidates(self, backlog, goal, capacity, previous, feedback):
        self.calls.append(("propose_candidates", goal, previous, feedback))
        return self.candidate_lists.pop(0)


class FakeProductBacklog(ProductBacklog):
    def __init__(self, stories=()):
        self.stories = list(stories)

    def items(self):
        return list(self.stories)


class FakeStoryTracker(StoryTracker):
    """Keeps everything in lists; fail_at=(method, n) makes the n-th call of that method raise."""

    def __init__(self, fail_at=None):
        self.stories = []  # (summary, description)
        self.updates = []  # (key, summary, description)
        self.sprints = []  # (name, goal, start, end)
        self.moved = []  # (sprint id, story keys)
        self.points = {}  # story key -> points
        self.tasks = []  # (story key, task summary)
        self.fail_at = fail_at
        self.counts = {}

    def _count(self, method):
        self.counts[method] = self.counts.get(method, 0) + 1
        if self.fail_at == (method, self.counts[method]):
            raise StoryTrackerError(f"{method} failed")

    def create_story(self, summary, description):
        self._count("create_story")
        self.stories.append((summary, description))
        return f"FAKE-{len(self.stories)}"

    def update_story(self, key, summary, description):
        self._count("update_story")
        self.updates.append((key, summary, description))

    def create_sprint(self, name, goal, start, end):
        self._count("create_sprint")
        self.sprints.append((name, goal, start, end))
        return f"sprint-{len(self.sprints)}"

    def move_to_sprint(self, sprint_id, story_keys):
        self._count("move_to_sprint")
        self.moved.append((sprint_id, list(story_keys)))

    def set_story_points(self, story_key, points):
        self._count("set_story_points")
        self.points[story_key] = points

    def create_task(self, story_key, task):
        self._count("create_task")
        self.tasks.append((story_key, task["summary"]))
        return f"TASK-{len(self.tasks)}"


class FakeWorkdir(Workdir):
    def __init__(self, is_root=True, branch="", changes="", path="/fake/workdir"):
        self.path = path
        self.is_root = is_root
        self.branch = branch
        self.changes = changes
        self.cloned = []

    def is_empty(self):
        return not self.is_root

    def is_repository_root(self):
        return self.is_root

    def current_branch(self):
        return self.branch

    def uncommitted_changes(self):
        return self.changes

    def clone(self, url):
        self.cloned.append(url)
        self.is_root = True
        return True, "Cloned."


class FakeDevelopmentWorkflow(DevelopmentWorkflow):
    """Returns the scripted step results in order; a scripted exception is raised instead."""

    def __init__(self, results=(), records=()):
        self.results = list(results)
        self.recorded = list(records)
        self.calls = []

    def _next(self):
        result = self.results.pop(0)
        if isinstance(result, Exception):
            raise result
        return result

    def start(self, development_id, task_key):
        self.calls.append(("start", development_id, task_key))
        return self._next()

    def answer(self, development_id, answer):
        self.calls.append(("answer", development_id, answer))
        return self._next()

    def retry(self, development_id):
        self.calls.append(("retry", development_id))
        return self._next()

    def records(self, development_id):
        self.calls.append(("records", development_id))
        return self.recorded


class FakePlanningWorkflow(PlanningWorkflow):
    """Returns the scripted step results in order; a scripted exception is raised instead."""

    def __init__(self, results=(), plan=None, records=()):
        self.results = list(results)
        self.plan = plan
        self.recorded = list(records)
        self.calls = []

    def _next(self):
        result = self.results.pop(0)
        if isinstance(result, Exception):
            raise result
        return result

    def start(self, planning_id, backlog, capacity):
        self.calls.append(("start", planning_id, [item["key"] for item in backlog], capacity))
        return self._next()

    def answer(self, planning_id, answer):
        self.calls.append(("answer", planning_id, answer))
        return self._next()

    def retry(self, planning_id):
        self.calls.append(("retry", planning_id))
        return self._next()

    def records(self, planning_id):
        self.calls.append(("records", planning_id))
        return self.recorded

    def sprint_plan(self, planning_id):
        self.calls.append(("sprint_plan", planning_id))
        return self.plan


class FakeStoryWorkflow(StoryWorkflow):
    """Returns the scripted steps in order; a scripted exception is raised instead."""

    def __init__(self, steps=()):
        self.steps = list(steps)
        self.calls = []

    def _next(self):
        step = self.steps.pop(0)
        if isinstance(step, Exception):
            raise step
        return step

    def generate(self, run_id, backlog):
        self.calls.append(("generate", run_id, backlog))
        return self._next()

    def add(self, run_id, backlog, request):
        self.calls.append(("add", run_id, backlog, request))
        return self._next()

    def refine(self, run_id, backlog, story):
        self.calls.append(("refine", run_id, backlog, story))
        return self._next()

    def answer(self, run_id, reply):
        self.calls.append(("answer", run_id, reply))
        return self._next()

    def retry(self, run_id):
        self.calls.append(("retry", run_id))
        return self._next()


def reviewed(new=(), refined=(), context="Context"):
    return StoriesReviewed(context, list(new), list(refined))


def waiting(question="Question?"):
    return WaitingForAnswer(question)


def finished(outcome="completed", summary="Done."):
    return Finished(outcome, summary)
