import json

from agent_flow.application.ports import (
    ChatModel,
    Connection,
    Developer,
    DevelopmentWorkflow,
    DocumentReader,
    Finished,
    PlanningWorkflow,
    ProductBacklog,
    ProductOwner,
    PullRequests,
    Questionnaires,
    StoriesReviewed,
    StoryWorkflow,
    TaskTracker,
    WaitingForAnswer,
    Workdir,
)
from agent_flow.domain.agent_run import AgentResult
from agent_flow.domain.backlog import Backlog
from agent_flow.domain.outcomes import COMPLETED
from agent_flow.domain.pull_request import PullRequestState, Review, ReviewState
from agent_flow.domain.question import answered
from agent_flow.domain.sprint import Sprint
from agent_flow.domain.story_run import Flow, RunStatus, StoryRun
from agent_flow.domain.survey import Questionnaire, QuestionType, SurveyQuestion
from agent_flow.domain.task import Task
from agent_flow.infrastructure.orchestration.langgraph.interrupts import ask_human
from agent_flow.infrastructure.repository.memory.backlog import MemoryBacklogRepository
from agent_flow.infrastructure.repository.memory.sprint import MemorySprintRepository
from agent_flow.infrastructure.repository.memory.task import MemoryTaskRepository

PULL_REQUEST = "https://github.com/acme/app/pull/1"  # the pull request FakePullRequests finds for the branch
HEAD_COMMIT = "c2"  # the latest commit of that pull request

SURVEY_SCALE = ("Muy en desacuerdo", "En desacuerdo", "Ni de acuerdo ni en desacuerdo", "De acuerdo", "Muy de acuerdo")
QUESTIONNAIRE = Questionnaire(
    SURVEY_SCALE,
    (
        SurveyQuestion("useful", QuestionType.LIKERT, "El agente me fue útil", True),
        SurveyQuestion("trust", QuestionType.LIKERT, "Confío en el trabajo del agente", True),
        SurveyQuestion("change", QuestionType.OPEN, "¿Qué cambiarías de la sesión?", False),
    ),
)


def review(state, reviewer="ana", body="", commit=HEAD_COMMIT):
    return Review(reviewer, state, commit, "2026-12-17T10:00:00Z", body)


def merged_pull_request(approved=True):
    reviews = (review(ReviewState.APPROVED),) if approved else ()
    return PullRequestState(PULL_REQUEST, open=False, merged=True, head_commit=HEAD_COMMIT, reviews=reviews)


def open_pull_request(*reviews):
    return PullRequestState(PULL_REQUEST, open=True, merged=False, head_commit=HEAD_COMMIT, reviews=reviews)


def closed_pull_request():
    return PullRequestState(PULL_REQUEST, open=False, merged=False, head_commit=HEAD_COMMIT)


def changes_requested_pull_request(body="Rename foo"):
    return open_pull_request(review(ReviewState.CHANGES_REQUESTED, body=body))


class FakePullRequests(PullRequests):
    """states and found (what each branch lookup finds) are pull request states, None or errors, used in order,
    repeating the last; reads and lookups keep what was asked."""

    def __init__(self, states=(), found=None):
        self.states = list(states) or [merged_pull_request()]
        self.found = list(found) if found is not None else [open_pull_request()]
        self.reads = []
        self.lookups = []

    def open_for_branch(self, remote, branch):
        self.lookups.append((remote, branch))
        found = self.found.pop(0) if len(self.found) > 1 else self.found[0]
        if isinstance(found, BaseException):
            raise found
        return found

    def read(self, address):
        self.reads.append(address)
        state = self.states.pop(0) if len(self.states) > 1 else self.states[0]
        if isinstance(state, BaseException):
            raise state
        return state


class FakeTaskTracker(TaskTracker):
    """done is whether the task is done, or the error the tracker raises; asked keeps the tasks asked about."""

    def __init__(self, done=True):
        self.done = done
        self.asked = []

    def is_done(self, key):
        self.asked.append(key)
        if isinstance(self.done, BaseException):
            raise self.done
        return self.done


class FakeDocumentReader(DocumentReader):
    """Returns the same text for any document, or raises the given error; keeps what it received."""

    def __init__(self, text="Document text", error=None):
        self._text = text
        self.error = error
        self.received: list[bytes] = []

    def text(self, content: bytes) -> str:
        self.received.append(content)
        if self.error:
            raise self.error
        return self._text


class FakeQuestionnaires(Questionnaires):
    """The same questionnaire for every flow."""

    def __init__(self, questionnaire: Questionnaire = QUESTIONNAIRE):
        self.questionnaire = questionnaire

    def get(self, flow):
        return self.questionnaire


def published(plan, sprint_id="42"):
    """The answer of a Developer that published the whole plan: task keys are TASK-1, TASK-2... in plan order."""
    stories, number = {}, 0
    for story in plan["stories"]:
        stories[story["key"]] = [f"TASK-{number + offset}" for offset in range(1, len(story["tasks"]) + 1)]
        number += len(story["tasks"])
    return "Published.\n```json\n" + json.dumps({"sprint_id": sprint_id, "stories": stories}) + "\n```"


class FakeDeveloper(Developer):
    """estimates, breakdowns and publications are the scripted outputs of their methods, used in order.

    plan, code and commit are one output or a list used in order, repeating the last; done and changes (a text or an AgentResult)
    answer move_to_done and list_requested_changes; continued keeps the session,
    the answers and the questions left of each plan, code, estimate and break_down call.
    Without scripted publications, publish_sprint answers as if it published the whole plan.
    """

    def __init__(
        self,
        fail_once=None,
        estimates=(),
        breakdowns=(),
        publications=(),
        plan="The plan.",
        code="The code.",
        commit="Committed.",
        done="Moved to done.",
        changes="Rename foo to bar.",
    ):
        self.calls = []
        self.commit_outputs = list(commit) if isinstance(commit, list) else [commit]
        self.done_output = done
        self.changes_output = changes
        self.continued = []
        self.fail_once = fail_once  # name of a method that raises the first time it is called
        self.plan_outputs = list(plan) if isinstance(plan, list) else [plan]
        self.code_outputs = list(code) if isinstance(code, list) else [code]
        self.estimates = list(estimates)
        self.breakdowns = list(breakdowns)
        self.publications = list(publications)

    def _result(self, output):
        return AgentResult(success=True, output=output, session="developer-session", model="fake-model")

    def _maybe_fail(self, method):
        if self.fail_once == method:
            self.fail_once = None
            raise RuntimeError(f"{method} failed")

    def prepare_repo(self, task, feedback="", session=None):
        self.calls.append(("prepare_repo", task, feedback))
        return self._result("Repository prepared.")

    def plan(self, task, feedback="", session=None, answers=None, questions_left=0):
        self.calls.append(("plan", task, feedback))
        self.continued.append(("plan", session, answers or [], questions_left))
        self._maybe_fail("plan")
        return self._scripted(self._next(self.plan_outputs))

    def code(self, task, feedback="", session=None, answers=None, questions_left=0):
        self.calls.append(("code", task, feedback))
        self.continued.append(("code", session, answers or [], questions_left))
        return self._scripted(self._next(self.code_outputs))

    def commit(self, session=None):
        self.calls.append(("commit",))
        return self._scripted(self._next(self.commit_outputs))

    def move_to_done(self, task, session=None):
        self.calls.append(("move_to_done", task))
        self._maybe_fail("move_to_done")
        return self._scripted(self.done_output)

    def list_requested_changes(self, task, pull_request, session=None):
        self.calls.append(("list_requested_changes", task, pull_request))
        self._maybe_fail("list_requested_changes")
        return self._scripted(self.changes_output)

    def estimate(self, goal, candidates, capacity, feedback="", session=None, answers=None, questions_left=0):
        self.calls.append(("estimate", goal, [item["key"] for item in candidates], capacity, feedback, session))
        self.continued.append(("estimate", session, answers or [], questions_left))
        return self._scripted(self.estimates.pop(0))

    def break_down(self, story, story_points, feedback="", session=None, answers=None, questions_left=0):
        self.calls.append(("break_down", story["key"], story_points, feedback, session))
        self.continued.append(("break_down", session, answers or [], questions_left))
        return self._scripted(self.breakdowns.pop(0))

    def publish_sprint(self, plan, sprint_name, sprint_start, sprint_end, feedback="", session=None):
        self.calls.append(("publish_sprint", sprint_name, sprint_start, sprint_end, feedback, session))
        self.published_plan = plan
        return self._scripted(self.publications.pop(0) if self.publications else published(plan))

    def _scripted(self, output):
        """An AgentResult is returned as it is; a string is a successful output."""
        return output if isinstance(output, AgentResult) else self._result(output)

    @staticmethod
    def _next(outputs):
        """The next scripted output; the last one repeats."""
        return outputs.pop(0) if len(outputs) > 1 else outputs[0]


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


DEFAULT_PRODUCT_GOAL = "Students follow their courses in one place."
ANSWERED_AT = "2026-11-30T12:00:00+00:00"


class FakeProductOwner(ProductOwner):
    """Returns the scripted answers; refined and added drafts, goals and candidate lists are used in order.

    The product goals too; when none is left, it proposes DEFAULT_PRODUCT_GOAL.
    asks maps a method (analyze_context, generate_stories, refine_story, add_story) to the questions it asks
    every time it runs, with the flow's real pause, as the agent's ask_human tool does.

    publish_stories keeps the key of a story that has one and gives FAKE-1, FAKE-2... to the new ones;
    fail_publishing=True makes it raise instead.
    """

    def __init__(
        self,
        asks=None,
        stories=(),
        refined=(),
        added=(),
        goals=(),
        candidates=(),
        fail_publishing=False,
        product_goals=(),
    ):
        self.asks = dict(asks or {})
        self.product_goals = list(product_goals)
        self.stories = list(stories)
        self.refined = list(refined)
        self.added = list(added)
        self.goals = list(goals)
        self.candidate_lists = list(candidates)
        self.fail_publishing = fail_publishing
        self.created = 0
        self.calls = []

    def _result(self, output):
        return AgentResult(success=True, output=output, model="fake-model")

    def _asking(self, task, output):
        """Ask the task's questions first: a resumed node runs again, and the output must be taken once."""
        questions = self.asks.get(task, [])
        asked = answered(questions, ask_human(questions), ANSWERED_AT) if questions else []
        return AgentResult(success=True, output=output(), model="fake-model", asked=asked)

    def analyze_context(self, instruction, context):
        self.calls.append(("analyze_context",))
        return self._asking("analyze_context", lambda: None)

    def propose_product_goal(self, instruction, context, previous, feedback):
        self.calls.append(("propose_product_goal", previous, feedback))
        return self._result(self.product_goals.pop(0) if self.product_goals else DEFAULT_PRODUCT_GOAL)

    def generate_stories(self, instruction, context, product_goal):
        self.product_goal_seen = product_goal
        self.calls.append(("generate_stories",))
        return self._asking("generate_stories", lambda: self.stories)

    def refine_story(self, instruction, context, product_goal, story, approved, new_feedback):
        self.product_goal_seen = product_goal
        self.calls.append(("refine_story", story["id"], new_feedback))
        self.approved_seen = approved
        return self._asking("refine_story", lambda: self.refined.pop(0))

    def add_story(self, instruction, context, product_goal, approved, request):
        self.product_goal_seen = product_goal
        self.calls.append(("add_story", request))
        return self._asking("add_story", lambda: self.added.pop(0))

    def propose_goal(self, backlog, capacity, product_goal, previous, feedback):
        self.product_goal_seen = product_goal
        self.calls.append(("propose_goal", capacity, previous, feedback))
        return self._result(self.goals.pop(0))

    def propose_candidates(self, backlog, goal, capacity, previous, feedback):
        self.calls.append(("propose_candidates", goal, previous, feedback))
        return self._result(self.candidate_lists.pop(0))

    def publish_stories(self, stories):
        self.calls.append(("publish_stories", [(story["id"], story["tracker_key"], story["i_want"]) for story in stories]))
        if self.fail_publishing:
            raise RuntimeError("Jira is down")
        keys = {}
        for story in stories:
            if not story["tracker_key"]:
                self.created += 1
            keys[story["id"]] = story["tracker_key"] or f"FAKE-{self.created}"
        return self._result(keys)


class FakeProductBacklog(ProductBacklog):
    def __init__(self, stories=()):
        self.stories = list(stories)

    def items(self):
        return list(self.stories)


class FakeConnection(Connection):
    """Passes its check, or raises the given error."""

    def __init__(self, id, name, error=None):
        self.id = id
        self.name = name
        self.error = error

    def check(self):
        if self.error:
            raise self.error


class FakeWorkdir(Workdir):
    def __init__(self, is_root=True, branch="", changes="", path="/fake/workdir", head=HEAD_COMMIT,
                 remote="https://github.com/acme/app.git"):
        self.path = path
        self.is_root = is_root
        self.branch = branch
        self.changes = changes
        self.head = head
        self.remote = remote
        self.cloned = []

    def is_empty(self):
        return not self.is_root

    def is_repository_root(self):
        return self.is_root

    def current_branch(self):
        return self.branch

    def uncommitted_changes(self):
        return self.changes

    def head_commit(self):
        return self.head

    def remote_url(self):
        return self.remote

    def clone(self, url):
        self.cloned.append(url)
        self.is_root = True
        return True, "Cloned."


class FakeDevelopmentWorkflow(DevelopmentWorkflow):
    """Returns the scripted step results in order; a scripted exception is raised instead.

    Each step first reports the next scripted stage, if there is one. records_by_development gives each development
    its own records; without it, every development has the same ones. pull_requests is the address each step leaves.
    """

    def __init__(self, results=(), records=(), stages=(), records_by_development=None, pull_requests=()):
        self.results = list(results)
        self.recorded = list(records)
        self.stages = list(stages)
        self.records_by_development = records_by_development
        self.pull_requests = list(pull_requests)
        self.opened = None
        self.calls = []

    def _next(self, on_stage):
        if self.stages:
            on_stage(self.stages.pop(0))
        if self.pull_requests:
            self.opened = self.pull_requests.pop(0)
        result = self.results.pop(0)
        if isinstance(result, Exception):
            raise result
        return result

    def start(self, development_id, task_key, on_stage):
        self.calls.append(("start", development_id, task_key))
        return self._next(on_stage)

    def answer(self, development_id, reply, on_stage):
        self.calls.append(("answer", development_id, reply))
        return self._next(on_stage)

    def retry(self, development_id, on_stage):
        self.calls.append(("retry", development_id))
        return self._next(on_stage)

    def records(self, development_id):
        self.calls.append(("records", development_id))
        if self.records_by_development is not None:
            return self.records_by_development.get(development_id, [])
        return self.recorded

    def pull_request(self, development_id):
        return self.opened


class FakePlanningWorkflow(PlanningWorkflow):
    """Returns the scripted step results in order; a scripted exception is raised instead."""

    def __init__(self, results=(), published=None, records=()):
        self.results = list(results)
        self.published = published
        self.recorded = list(records)
        self.calls = []

    def _next(self):
        result = self.results.pop(0)
        if isinstance(result, Exception):
            raise result
        return result

    def start(self, planning_id, backlog, capacity, sprint_name, sprint_start, sprint_end, product_goal):
        self.product_goal = product_goal
        self.calls.append(
            ("start", planning_id, [item["key"] for item in backlog], capacity, sprint_name, sprint_start, sprint_end)
        )
        return self._next()

    def answer(self, planning_id, reply):
        self.calls.append(("answer", planning_id, reply))
        return self._next()

    def retry(self, planning_id):
        self.calls.append(("retry", planning_id))
        return self._next()

    def records(self, planning_id):
        self.calls.append(("records", planning_id))
        return self.recorded

    def publication(self, planning_id):
        self.calls.append(("publication", planning_id))
        if isinstance(self.published, Exception):
            raise self.published
        return self.published


class FakeStoryWorkflow(StoryWorkflow):
    """Returns the scripted steps in order; a scripted exception is raised instead.

    Every run has the same scripted records.
    """

    def __init__(self, steps=(), records=()):
        self.steps = list(steps)
        self.recorded = list(records)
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

    def records(self, run_id):
        self.calls.append(("records", run_id))
        return list(self.recorded)


def reviewed(new=(), refined=(), context="Context", published=None, product_goal=""):
    return StoriesReviewed(context, list(new), list(refined), dict(published or {}), product_goal)


def backlogs_after_kickoff(product_goal=""):
    """A backlog repository whose backlog finished its generate run: the kickoff is done."""
    run = StoryRun("kickoff", "b1", Flow.GENERATE, "this-machine", status=RunStatus.FINISHED)
    backlogs = MemoryBacklogRepository()
    backlogs.save(Backlog("b1", "Write the stories", "Context", runs=[run], product_goal=product_goal))
    return backlogs


QUESTION = {
    "header": "Users",
    "question": "Who books the rooms?",
    "options": [
        {"label": "Teachers", "description": "Only the teachers"},
        {"label": "Everyone", "description": "Teachers and students"},
    ],
    "multi_select": False,
}
TEACHERS = {"selected": ["Teachers"], "other": "", "unknown": False}


def waiting(question="Question?", questions=()):
    return WaitingForAnswer(question, list(questions))


def finished(outcome="completed", summary="Done."):
    return Finished(outcome, summary)


def done_tasks(*keys: str) -> MemoryTaskRepository:
    """A task repository where each of these tasks has a completed development."""
    tasks = MemoryTaskRepository()
    for key in keys:
        task = Task(key)
        task.start_development(f"d-{key}", "developer").finish(COMPLETED, "Merged.")
        tasks.save(task)
    return tasks


def planned_sprints(*task_keys: str) -> MemorySprintRepository:
    """Sprint 1 planned and published with these tasks, so they can be developed."""
    sprint = Sprint(1, "42", {"US-1": list(task_keys)})
    sprint.start_planning("p1", "planner", capacity=20, weeks=1).finish(COMPLETED, "Published.")
    sprints = MemorySprintRepository()
    sprints.save(sprint)
    return sprints
