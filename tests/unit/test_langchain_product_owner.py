import pytest
from langchain_core.language_models.fake_chat_models import GenericFakeChatModel
from langchain_core.messages import AIMessage, HumanMessage, ToolMessage
from langgraph.checkpoint.memory import InMemorySaver
from pydantic import Field

from agent_flow.domain.backlog import Backlog
from agent_flow.domain.story import new_story, reopen
from agent_flow.infrastructure.agents.product_owner.langchain.product_owner import (
    ASKING_TASKS,
    TASKS,
    AgentDidNotAnswer,
    LangChainProductOwner,
    add_tokens,
)
from agent_flow.infrastructure.agents.product_owner.langchain.timing import read_time
from agent_flow.infrastructure.agents.product_owner.langchain.tools import list_approved_stories, list_sections, read_section
from agent_flow.infrastructure.orchestration.langgraph.interrupts import ask_human
from agent_flow.infrastructure.orchestration.langgraph.user_stories_workflow import LangGraphStoryWorkflow
from agent_flow.infrastructure.orchestration.langgraph.workflows.user_stories import build_user_stories_graph
from agent_flow.infrastructure.story_tracker.jira_mcp import JiraMcpClient
from tests.fakes import QUESTION, TEACHERS

DOCUMENT = """# Room booking

## Users
- Teachers book rooms.

## Scope
Only engineering rooms.
"""

DRAFT = {
    "as_a": "teacher",
    "i_want": "to book a room",
    "so_that": "I teach my class",
    "acceptance_criteria": ["The room is booked"],
    "source": "Teachers book rooms.",
    "open_questions": [],
}


class ScriptedChatModel(GenericFakeChatModel):
    """A fake model that answers with the given messages in order and remembers what it was sent."""

    sent: list = Field(default_factory=list)

    def bind_tools(self, tools, **kwargs):
        return self

    def _generate(self, messages, stop=None, run_manager=None, **kwargs):
        self.sent.append(messages)
        return super()._generate(messages, stop=stop, run_manager=run_manager, **kwargs)


def call(tool, call_id, **args):
    return AIMessage(content="", tool_calls=[{"name": tool, "args": args, "id": call_id}])


def scripted(*answers):
    return ScriptedChatModel(messages=iter(answers))


def used(message, input_tokens, output_tokens, cache_read=0, cache_write=0, reasoning=0):
    """The message with the model and the tokens the provider reports, as LangChain gives them."""
    return message.model_copy(
        update={
            "response_metadata": {"model_name": "openai/gpt-test"},
            "usage_metadata": {
                "input_tokens": input_tokens,
                "output_tokens": output_tokens,
                "total_tokens": input_tokens + output_tokens,
                "input_token_details": {"cache_read": cache_read, "cache_creation": cache_write},
                "output_token_details": {"reasoning": reasoning},
            },
        }
    )


def tool_results(model):
    """What the tools returned, as the model saw it in its last call."""
    return [message.content for message in model.sent[-1] if isinstance(message, ToolMessage)]


def never_ask(questions):
    pytest.fail(f"the human was asked {questions}")


def product_owner(model, **options):
    """The Product Owner with the limit of questions the flow gives it, unless the test sets another one."""
    return LangChainProductOwner(model, **{"max_questions": 10, **options})


def test_the_agent_reads_the_context_with_its_tools():
    model = scripted(
        call("list_sections", "1"),
        call("read_section", "2", title="Users"),
        call("Generation", "3", stories=[DRAFT]),
    )

    stories = product_owner(model, ask=never_ask).generate_stories("Write the stories", DOCUMENT, "").output

    assert stories == [DRAFT]
    assert tool_results(model)[:2] == ["Users\nScope", "- Teachers book rooms."]

def test_the_context_is_not_in_the_message():
    model = scripted(call("Analysis", "1"))

    result = product_owner(model, ask=never_ask).analyze_context("Write the stories", DOCUMENT)

    assert result.asked == []
    assert "Teachers book rooms" not in str(model.sent[0])


def test_the_analysis_asks_with_options_and_keeps_only_each_question_and_its_answer():
    asked = []

    def ask(questions):
        asked.append(questions)
        return [TEACHERS]

    model = scripted(call("ask_human", "1", questions=[QUESTION]), call("Analysis", "2"))

    result = product_owner(model, ask=ask).analyze_context("Write the stories", DOCUMENT)

    assert asked == [[QUESTION]]
    assert [(pair["question"], pair["answer"]) for pair in result.asked] == [("Who books the rooms?", "Teachers")]
    assert tool_results(model) == ["Q: Who books the rooms?\nA: Teachers"]


def test_past_its_limit_the_product_owner_asks_nothing_more():
    asked = []

    def ask(questions):
        asked.append(questions)
        return [TEACHERS]

    model = scripted(
        call("ask_human", "1", questions=[QUESTION]),
        call("ask_human", "2", questions=[QUESTION]),
        call("Analysis", "3"),
    )

    result = product_owner(model, ask=ask, max_questions=1).analyze_context("Write the stories", DOCUMENT)

    assert len(asked) == len(result.asked) == 1
    assert tool_results(model)[-1].startswith("Nothing was asked: only 0 of your 1 questions are left.")


def test_a_question_that_breaks_the_rules_goes_back_to_the_model():
    one_option = {**QUESTION, "options": QUESTION["options"][:1]}
    model = scripted(call("ask_human", "1", questions=[one_option]), call("Analysis", "2"))

    result = product_owner(model, ask=never_ask).analyze_context("Write the stories", DOCUMENT)

    assert result.asked == []
    assert "give 2 to 4 options, or none" in tool_results(model)[0]


def test_without_a_way_to_ask_the_product_owner_cannot_analyze_or_write_stories():
    owner = product_owner(scripted())

    with pytest.raises(RuntimeError):
        owner.analyze_context("Write the stories", DOCUMENT)
    with pytest.raises(RuntimeError):
        owner.generate_stories("Write the stories", DOCUMENT, "")


def test_a_refinement_pauses_inside_the_review_and_resumes_from_the_question():
    model = scripted(call("ask_human", "1", questions=[QUESTION]), call("DraftAnswer", "2", **DRAFT))
    stories = LangGraphStoryWorkflow(
        build_user_stories_graph(product_owner(model, ask=ask_human), 3, checkpointer=InMemorySaver())
    )
    backlog = Backlog("b1", "Write the stories", DOCUMENT, [new_story(1, DRAFT)])

    step = stories.refine("run-1", backlog, reopen(backlog.stories[0], "Shorter"))
    assert step.questions == [QUESTION]

    step = stories.answer("run-1", [TEACHERS])
    assert step.question.startswith("Story 1 of 1")
    assert len(model.sent) == 2


def test_the_analysis_pauses_the_flow_and_resumes_from_the_question():
    model = scripted(
        call("ask_human", "1", questions=[QUESTION]),
        call("Analysis", "2"),
        call("ProductGoalAnswer", "3", goal="Teachers book rooms."),
    )
    stories = LangGraphStoryWorkflow(
        build_user_stories_graph(product_owner(model, ask=ask_human), 3, checkpointer=InMemorySaver())
    )

    step = stories.generate("run-1", Backlog("b1", "Write the stories", DOCUMENT))
    assert step.questions == [QUESTION]

    step = stories.answer("run-1", [TEACHERS])
    assert step.question.startswith("The Product Owner proposes this product goal:")
    assert len(model.sent) == 3
    assert [m.content for m in model.sent[1] if isinstance(m, ToolMessage)] == ["Q: Who books the rooms?\nA: Teachers"]


def test_the_time_of_a_run_adds_up_its_model_and_tool_calls_only():
    messages = [
        HumanMessage("Write the stories"),
        AIMessage("", response_metadata={"started_at": "2026-11-30T12:00:00+00:00", "duration_s": 1.5}),
        ToolMessage("Teachers", tool_call_id="1", response_metadata={"started_at": "2026-11-30T13:00:00+00:00", "duration_s": 0.25}),
    ]

    assert read_time(messages) == ("2026-11-30T12:00:00+00:00", 1.75)
    assert read_time(messages[:1]) == (None, None)


def test_each_run_reports_when_it_started_and_how_long_it_worked():
    result = product_owner(scripted(call("Analysis", "1")), ask=never_ask).analyze_context("Write", DOCUMENT)

    assert result.started_at is not None
    assert result.duration_s is not None


def test_the_stories_are_asked_with_the_product_goal():
    model = scripted(call("Generation", "1", stories=[DRAFT]))

    product_owner(model, ask=never_ask).generate_stories("Write the stories", DOCUMENT, "Teachers book rooms.")

    message = model.sent[0][-1].content
    assert message == "Instruction from the student:\nWrite the stories\n\nProduct goal:\nTeachers book rooms."


def test_the_product_owner_proposes_the_product_goal_from_the_context():
    model = scripted(
        call("read_section", "1", title="Users"),
        call("ProductGoalAnswer", "2", goal=" Teachers book rooms without the secretary. "),
    )

    goal = product_owner(model).propose_product_goal("Write the stories", DOCUMENT, None, "").output

    assert goal == "Teachers book rooms without the secretary."
    assert tool_results(model) == ["- Teachers book rooms."]
    message = model.sent[0][-1].content
    assert message == "Instruction from the student:\nWrite the stories"


def test_the_product_owner_sees_its_previous_product_goal_and_the_feedback():
    model = scripted(call("ProductGoalAnswer", "1", goal="Teachers book rooms."))

    product_owner(model).propose_product_goal("Write the stories", DOCUMENT, "Everything.", "Shorter")

    message = model.sent[0][-1].content
    assert "Your previous product goal:\nEverything." in message
    assert message.endswith("Feedback on your previous product goal:\nShorter")


def test_the_agent_sees_the_approved_stories():
    approved = [new_story(1, DRAFT)]
    model = scripted(
        call("list_approved_stories", "1"),
        call("DraftAnswer", "2", **{**DRAFT, "i_want": "to cancel a booking"}),
    )

    draft = product_owner(model, ask=never_ask).add_story("Write the stories", DOCUMENT, "", approved, "Cancel a booking").output

    assert draft["i_want"] == "to cancel a booking"
    assert "[US-1]" in tool_results(model)[0]


def test_a_validation_error_goes_back_to_the_model():
    model = scripted(
        call("DraftAnswer", "1", **{**DRAFT, "source": "   "}),
        call("DraftAnswer", "2", **DRAFT),
    )
    story = new_story(1, DRAFT)

    draft = product_owner(model, ask=never_ask).refine_story("Write the stories", DOCUMENT, "", story, [], "Shorter").output

    assert draft == DRAFT
    assert "must not be empty" in tool_results(model)[0]


def test_a_plain_text_answer_is_an_error():
    model = scripted(AIMessage(content="Here are your stories."))

    with pytest.raises(AgentDidNotAnswer):
        product_owner(model, ask=never_ask).generate_stories("Write the stories", DOCUMENT, "")


def test_the_agent_stops_at_the_call_limit():
    model = scripted(call("list_sections", "1"), call("Generation", "2", stories=[DRAFT]))

    with pytest.raises(AgentDidNotAnswer):
        product_owner(model, max_model_calls=1, ask=never_ask).generate_stories("Write the stories", DOCUMENT, "")

    assert len(model.sent) == 1


class Steps:
    """The model's answers in order; an exception in the list is raised instead, like a failing API."""

    def __init__(self, *steps):
        self.steps = list(steps)

    def __iter__(self):
        return self

    def __next__(self):
        step = self.steps.pop(0)
        if isinstance(step, Exception):
            raise step
        return step


@pytest.mark.parametrize(
    "failure, max_model_calls, error",
    [
        ([RuntimeError("503 provider down")], 20, RuntimeError),
        ([AIMessage(content="No hay nada más que preguntar.")], 20, AgentDidNotAnswer),
        ([call("list_sections", "2"), call("list_sections", "3")], 2, AgentDidNotAnswer),
    ],
)
def test_a_retry_after_the_human_answered_goes_on_without_asking_again(failure, max_model_calls, error):
    model = ScriptedChatModel(
        messages=Steps(
            call("ask_human", "1", questions=[QUESTION]),
            *failure,
            call("Analysis", "4"),
            call("ProductGoalAnswer", "5", goal="Teachers book rooms."),
        )
    )
    owner = product_owner(model, max_model_calls=max_model_calls, ask=ask_human)
    stories = LangGraphStoryWorkflow(build_user_stories_graph(owner, 3, checkpointer=InMemorySaver()))
    stories.generate("run-1", Backlog("b1", "Write the stories", DOCUMENT))

    with pytest.raises(error):
        stories.answer("run-1", [TEACHERS])
    step = stories.retry("run-1")

    assert step.question.startswith("The Product Owner proposes this product goal:")
    asked = [m for m in model.sent[-2] if isinstance(m, ToolMessage) and m.name == "ask_human"]
    assert [m.content for m in asked] == ["Q: Who books the rooms?\nA: Teachers"]


def test_a_retry_after_the_model_failed_before_asking_asks_the_question():
    model = ScriptedChatModel(
        messages=Steps(
            RuntimeError("503 provider down"),
            call("ask_human", "1", questions=[QUESTION]),
            call("Analysis", "2"),
            call("ProductGoalAnswer", "3", goal="Teachers book rooms."),
        )
    )
    stories = LangGraphStoryWorkflow(build_user_stories_graph(product_owner(model, ask=ask_human), 3, checkpointer=InMemorySaver()))
    with pytest.raises(RuntimeError, match="503"):
        stories.generate("run-1", Backlog("b1", "Write the stories", DOCUMENT))

    assert stories.retry("run-1").questions == [QUESTION]
    assert stories.answer("run-1", [TEACHERS]).question.startswith("The Product Owner proposes this product goal:")


def test_a_retry_after_the_human_answered_can_ask_a_new_question():
    rooms = {**QUESTION, "question": "Which rooms can be booked?"}
    model = ScriptedChatModel(
        messages=Steps(
            call("ask_human", "1", questions=[QUESTION]),
            RuntimeError("503 provider down"),
            call("ask_human", "2", questions=[rooms]),
            call("Analysis", "3"),
            call("ProductGoalAnswer", "4", goal="Teachers book rooms."),
        )
    )
    stories = LangGraphStoryWorkflow(build_user_stories_graph(product_owner(model, ask=ask_human), 3, checkpointer=InMemorySaver()))
    stories.generate("run-1", Backlog("b1", "Write the stories", DOCUMENT))
    with pytest.raises(RuntimeError, match="503"):
        stories.answer("run-1", [TEACHERS])

    assert stories.retry("run-1").questions == [rooms]
    assert stories.answer("run-1", [TEACHERS]).question.startswith("The Product Owner proposes this product goal:")


def test_only_the_first_ask_human_of_a_turn_asks():
    asked = []

    def ask(questions):
        asked.append(questions)
        return [TEACHERS]

    both = AIMessage(
        content="",
        tool_calls=[
            {"name": "ask_human", "args": {"questions": [QUESTION]}, "id": "1"},
            {"name": "ask_human", "args": {"questions": [QUESTION]}, "id": "2"},
        ],
    )
    model = scripted(both, call("Analysis", "3"))

    result = product_owner(model, ask=ask).analyze_context("Write the stories", DOCUMENT)

    assert len(asked) == len(result.asked) == 1
    assert "Nothing was asked: put all your questions in a single ask_human call." in tool_results(model)


def together(*calls):
    """One model turn with several tool calls."""
    return AIMessage(content="", tool_calls=[{"name": name, "args": args, "id": str(i)} for i, (name, args) in enumerate(calls)])


def test_nothing_is_asked_in_the_turn_that_already_gave_the_answer():
    model = scripted(together(("ask_human", {"questions": [QUESTION]}), ("Analysis", {})))

    result = product_owner(model, ask=never_ask).analyze_context("Write the stories", DOCUMENT)

    assert result.asked == []


def test_a_question_asked_with_an_invalid_answer_is_asked_before_the_answer_is_fixed():
    invalid = {**DRAFT, "source": "   "}
    model = scripted(together(("ask_human", {"questions": [QUESTION]}), ("DraftAnswer", invalid)), call("DraftAnswer", "3", **DRAFT))

    result = product_owner(model, ask=lambda questions: [TEACHERS]).add_story(
        "Write the stories", DOCUMENT, "", [], "Cancel a booking"
    )

    assert result.output == DRAFT
    assert [(pair["question"], pair["answer"]) for pair in result.asked] == [("Who books the rooms?", "Teachers")]


def test_an_api_error_reaches_the_flow_as_it_is():
    def failing():
        raise RuntimeError("401 invalid API key")
        yield

    with pytest.raises(RuntimeError, match="401 invalid API key"):
        product_owner(ScriptedChatModel(messages=failing()), ask=never_ask).generate_stories("Write the stories", DOCUMENT, "")


def test_the_answer_comes_with_the_model_and_the_tokens_of_all_its_calls():
    model = scripted(
        used(call("list_sections", "1"), input_tokens=100, output_tokens=10, reasoning=4),
        used(
            call("Generation", "2", stories=[DRAFT]), input_tokens=300, output_tokens=50, cache_read=80, cache_write=20
        ),
    )

    result = product_owner(model, ask=never_ask).generate_stories("Write the stories", DOCUMENT, "")

    assert result.success
    assert result.model == "openai/gpt-test"
    # each token counted once, as OpenCode does: input 100 + (300 - 80 - 20), output (10 - 4) + 50
    assert result.usage == {
        "input_tokens": 300,
        "output_tokens": 56,
        "reasoning_tokens": 4,
        "cache_read_tokens": 80,
        "cache_write_tokens": 20,
    }


def test_without_reported_tokens_the_usage_is_none():
    result = product_owner(scripted(call("Analysis", "1")), ask=never_ask).analyze_context("Write", DOCUMENT)

    assert result.usage is None


@pytest.mark.parametrize("task", TASKS)
def test_each_task_prompt_names_exactly_its_tools(task):
    system_prompt, tools, _ = TASKS[task]

    for tool in [list_sections, read_section, list_approved_stories]:
        assert (tool.name in system_prompt) == (tool in tools), tool.name
    assert "ask_human" not in system_prompt


@pytest.mark.parametrize("task", ASKING_TASKS)
def test_each_asking_task_prompt_names_its_tools_and_ask_human(task):
    system_prompt, tools, _ = ASKING_TASKS[task]
    prompt = system_prompt(10)

    for tool in [list_sections, read_section, list_approved_stories]:
        assert (tool.name in prompt) == (tool in tools), tool.name
    assert "ask_human" in prompt


BACKLOG = [{"key": "SCRUM-1", "summary": "Book a room", "description": "As a teacher I want to book a room.", "story_points": None}]


def test_the_product_owner_proposes_the_sprint_goal_from_the_backlog():
    model = scripted(call("SprintGoalAnswer", "1", goal="Teachers can book rooms."))

    goal = product_owner(model).propose_goal(BACKLOG, 20, "", None, "").output

    assert goal == "Teachers can book rooms."
    message = model.sent[0][-1].content
    assert "Product goal" not in message
    assert "Capacity of the team: 20 story points." in message
    assert "[SCRUM-1] Book a room" in message
    assert "previous goal" not in message


def test_the_sprint_goal_is_asked_with_the_product_goal():
    model = scripted(call("SprintGoalAnswer", "1", goal="Teachers can book rooms."))

    product_owner(model).propose_goal(BACKLOG, 20, "Teachers book rooms on their own.", None, "")

    assert model.sent[0][-1].content.startswith("Product goal:\nTeachers book rooms on their own.\n\nCapacity")


def test_the_product_owner_sees_its_previous_goal_and_the_feedback():
    model = scripted(call("SprintGoalAnswer", "1", goal="Teachers can book."))

    product_owner(model).propose_goal(BACKLOG, 20, "", "Everything.", "The human replied:\nA shorter goal")

    message = model.sent[0][-1].content
    assert "Your previous goal:\nEverything." in message
    assert message.endswith("Feedback on your previous goal:\nThe human replied:\nA shorter goal")


def test_the_product_owner_chooses_the_stories_for_the_approved_goal():
    model = scripted(call("CandidatesAnswer", "1", candidates=["SCRUM-1"]))

    owner = product_owner(model)

    candidates = owner.propose_candidates(BACKLOG, "Teachers can book rooms.", 20, ["SCRUM-2"], "Add one").output

    assert candidates == ["SCRUM-1"]
    message = model.sent[0][-1].content
    assert message.startswith("Approved sprint goal:\nTeachers can book rooms.")
    assert "Your previous choice:\nSCRUM-2" in message
    assert message.endswith("Feedback on your previous choice:\nAdd one")


def test_the_product_owner_publishes_the_stories_with_its_jira_tools():
    calls = []

    def call_tool(name, arguments):
        calls.append((name, arguments))
        return {"id": "10005", "key": "SCRUM-9"}

    model = scripted(
        call("create_story", "1", summary="to book a room", description="[US-1]..."),
        call("PublishAnswer", "2", stories=[{"id": "US-1", "key": "SCRUM-9"}, {"id": "US-2", "key": "SCRUM-4"}]),
    )
    jira = JiraMcpClient("https://example.atlassian.net", "ana@example.com", "token", call_tool)
    new = {**new_story(1, DRAFT), "status": "approved"}
    refined = {**new_story(2, DRAFT), "status": "approved", "tracker_key": "SCRUM-4"}

    keys = product_owner(model, jira=jira, project_key="SCRUM").publish_stories([new, refined]).output

    assert keys == {"US-1": "SCRUM-9", "US-2": "SCRUM-4"}
    assert calls[0][0] == "createJiraIssue"
    assert tool_results(model) == ["Created SCRUM-9."]
    message = model.sent[0][-1].content
    assert "[US-1] new\nSummary: Como teacher, quiero to book a room\nDescription:\n[US-1]" in message
    assert "[US-2] update SCRUM-4\n" in message


def test_without_jira_the_product_owner_cannot_publish():
    with pytest.raises(RuntimeError, match="no Jira project"):
        product_owner(scripted()).publish_stories([new_story(1, DRAFT)])


def test_the_candidates_cannot_be_empty():
    model = scripted(
        call("CandidatesAnswer", "1", candidates=[" "]),
        call("CandidatesAnswer", "2", candidates=["SCRUM-1"]),
    )

    candidates = product_owner(model).propose_candidates(BACKLOG, "Teachers can book.", 20, None, "").output

    assert candidates == ["SCRUM-1"]
    assert "choose at least one story" in tool_results(model)[0]


def test_the_token_counts_never_go_below_zero():
    tokens = {
        "input_tokens": 10,
        "output_tokens": 5,
        "input_token_details": {"cache_read": 20},
        "output_token_details": {"reasoning": 8},
    }

    usage = add_tokens(None, tokens)

    assert (usage["input_tokens"], usage["output_tokens"]) == (0, 0)
