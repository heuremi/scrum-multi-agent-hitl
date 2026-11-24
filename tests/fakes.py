from dataclasses import replace

from agent_flow.application.ports import (
    ChatModel,
    Developer,
    DevelopmentWorkflow,
    Finished,
    ProductOwner,
    StoriesReviewed,
    StoryTracker,
    StoryWorkflow,
    WaitingForAnswer,
    Workdir,
)
from agent_flow.domain.agent_run import AgentResult


class FakeDeveloper(Developer):
    def __init__(self, fail_once=None):
        self.calls = []
        self.fail_once = fail_once  # name of a method that raises the first time it is called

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
    """Returns the scripted questions and drafts; refined and added drafts are used in order."""

    def __init__(self, questions=(), stories=(), refined=(), added=()):
        self.questions = list(questions)
        self.stories = list(stories)
        self.refined = list(refined)
        self.added = list(added)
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


class FakeStoryTracker(StoryTracker):
    def __init__(self):
        self.stories = []
        self.updates = []

    def create_story(self, summary, description):
        self.stories.append((summary, description))
        return f"FAKE-{len(self.stories)}"

    def update_story(self, key, summary, description):
        self.updates.append((key, summary, description))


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


class FakeStoryWorkflow(StoryWorkflow):
    """Returns the scripted steps in order; a scripted exception is raised instead.

    A StoriesReviewed without backlog_id gets the one of the run.
    """

    def __init__(self, steps=()):
        self.steps = list(steps)
        self.calls = []
        self.backlog_id = ""

    def _next(self):
        step = self.steps.pop(0)
        if isinstance(step, Exception):
            raise step
        if isinstance(step, StoriesReviewed) and not step.backlog_id:
            step = replace(step, backlog_id=self.backlog_id)
        return step

    def generate(self, run_id, backlog):
        self.calls.append(("generate", run_id, backlog))
        self.backlog_id = backlog.id
        return self._next()

    def add(self, run_id, backlog, request):
        self.calls.append(("add", run_id, backlog, request))
        self.backlog_id = backlog.id
        return self._next()

    def refine(self, run_id, backlog, story):
        self.calls.append(("refine", run_id, backlog, story))
        self.backlog_id = backlog.id
        return self._next()

    def answer(self, run_id, reply):
        self.calls.append(("answer", run_id, reply))
        return self._next()

    def retry(self, run_id):
        self.calls.append(("retry", run_id))
        return self._next()


def reviewed(new=(), refined=(), context="Context"):
    return StoriesReviewed("", context, list(new), list(refined))


def waiting(question="Question?"):
    return WaitingForAnswer(question)


def finished(outcome="completed", summary="Done."):
    return Finished(outcome, summary)
