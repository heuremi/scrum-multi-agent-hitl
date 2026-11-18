from agent_flow.application.ports import (
    WAITING,
    ChatModel,
    Developer,
    ProductOwner,
    SessionService,
    SessionStatus,
    StoryTracker,
    Workdir,
)
from agent_flow.domain.agent_run import AgentResult


class FakeDeveloper(Developer):
    def __init__(self):
        self.calls = []

    def _result(self, output):
        return AgentResult(success=True, output=output, session="developer-session", model="fake-model")

    def prepare_repo(self, task, feedback="", session=None):
        self.calls.append(("prepare_repo", task, feedback))
        return self._result("Repository prepared.")

    def plan(self, task, feedback="", session=None):
        self.calls.append(("plan", task, feedback))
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
        return self.refined.pop(0)

    def add_story(self, instruction, context, approved, request):
        self.calls.append(("add_story", request))
        return self.added.pop(0)


class FakeStoryTracker(StoryTracker):
    def __init__(self):
        self.stories = []

    def create_story(self, summary, description):
        self.stories.append((summary, description))
        return f"FAKE-{len(self.stories)}"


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


class FakeSessionService(SessionService):
    def start(self, issue_key):
        return SessionStatus("fake-thread", WAITING, question=f"Question about {issue_key}")

    def status(self, thread_id):
        return SessionStatus(thread_id, WAITING, question="Question")

    def resume(self, thread_id, reply=None):
        return self.status(thread_id)

    def records(self, thread_id):
        return []
