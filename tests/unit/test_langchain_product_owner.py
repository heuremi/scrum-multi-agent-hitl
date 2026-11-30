import pytest
from langchain_core.language_models.fake_chat_models import GenericFakeChatModel
from langchain_core.messages import AIMessage, ToolMessage
from pydantic import Field

from agent_flow.domain.story import new_story
from agent_flow.infrastructure.agents.product_owner.langchain.product_owner import (
    TASKS,
    AgentDidNotAnswer,
    LangChainProductOwner,
    add_tokens,
)
from agent_flow.infrastructure.agents.product_owner.langchain.tools import list_approved_stories, list_sections, read_section
from agent_flow.infrastructure.story_tracker.jira_mcp import JiraMcpClient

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


def test_the_agent_reads_the_context_with_its_tools():
    model = scripted(
        call("list_sections", "1"),
        call("read_section", "2", title="Users"),
        call("Generation", "3", stories=[DRAFT]),
    )

    stories = LangChainProductOwner(model).generate_stories("Write the stories", DOCUMENT, "").output

    assert stories == [DRAFT]
    assert tool_results(model)[:2] == ["Users\nScope", "- Teachers book rooms."]


def test_the_context_is_not_in_the_message():
    model = scripted(call("Analysis", "1", questions=["Who approves special rooms?"]))

    questions = LangChainProductOwner(model).analyze_context("Write the stories", DOCUMENT).output

    assert questions == ["Who approves special rooms?"]
    assert "Teachers book rooms" not in str(model.sent[0])


def test_the_stories_are_asked_with_the_product_goal():
    model = scripted(call("Generation", "1", stories=[DRAFT]))

    LangChainProductOwner(model).generate_stories("Write the stories", DOCUMENT, "Teachers book rooms.")

    message = model.sent[0][-1].content
    assert message == "Instruction from the student:\nWrite the stories\n\nProduct goal:\nTeachers book rooms."


def test_the_product_owner_proposes_the_product_goal_from_the_context():
    model = scripted(
        call("read_section", "1", title="Users"),
        call("ProductGoalAnswer", "2", goal=" Teachers book rooms without the secretary. "),
    )

    goal = LangChainProductOwner(model).propose_product_goal("Write the stories", DOCUMENT, None, "").output

    assert goal == "Teachers book rooms without the secretary."
    assert tool_results(model) == ["- Teachers book rooms."]
    message = model.sent[0][-1].content
    assert message == "Instruction from the student:\nWrite the stories"


def test_the_product_owner_sees_its_previous_product_goal_and_the_feedback():
    model = scripted(call("ProductGoalAnswer", "1", goal="Teachers book rooms."))

    LangChainProductOwner(model).propose_product_goal("Write the stories", DOCUMENT, "Everything.", "Shorter")

    message = model.sent[0][-1].content
    assert "Your previous product goal:\nEverything." in message
    assert message.endswith("Feedback on your previous product goal:\nShorter")


def test_the_agent_sees_the_approved_stories():
    approved = [new_story(1, DRAFT)]
    model = scripted(
        call("list_approved_stories", "1"),
        call("DraftAnswer", "2", **{**DRAFT, "i_want": "to cancel a booking"}),
    )

    draft = LangChainProductOwner(model).add_story("Write the stories", DOCUMENT, "", approved, "Cancel a booking").output

    assert draft["i_want"] == "to cancel a booking"
    assert "[US-1]" in tool_results(model)[0]


def test_a_validation_error_goes_back_to_the_model():
    model = scripted(
        call("DraftAnswer", "1", **{**DRAFT, "source": "   "}),
        call("DraftAnswer", "2", **DRAFT),
    )
    story = new_story(1, DRAFT)

    draft = LangChainProductOwner(model).refine_story("Write the stories", DOCUMENT, "", story, [], [], "Shorter").output

    assert draft == DRAFT
    assert "must not be empty" in tool_results(model)[0]


def test_a_plain_text_answer_is_an_error():
    model = scripted(AIMessage(content="Here are your stories."))

    with pytest.raises(AgentDidNotAnswer):
        LangChainProductOwner(model).generate_stories("Write the stories", DOCUMENT, "")


def test_the_agent_stops_at_the_call_limit():
    model = scripted(call("list_sections", "1"), call("Generation", "2", stories=[DRAFT]))

    with pytest.raises(AgentDidNotAnswer):
        LangChainProductOwner(model, max_model_calls=1).generate_stories("Write the stories", DOCUMENT, "")

    assert len(model.sent) == 1


def test_an_api_error_reaches_the_flow_as_it_is():
    def failing():
        raise RuntimeError("401 invalid API key")
        yield

    with pytest.raises(RuntimeError, match="401 invalid API key"):
        LangChainProductOwner(ScriptedChatModel(messages=failing())).generate_stories("Write the stories", DOCUMENT, "")


def test_the_answer_comes_with_the_model_and_the_tokens_of_all_its_calls():
    model = scripted(
        used(call("list_sections", "1"), input_tokens=100, output_tokens=10, reasoning=4),
        used(
            call("Generation", "2", stories=[DRAFT]), input_tokens=300, output_tokens=50, cache_read=80, cache_write=20
        ),
    )

    result = LangChainProductOwner(model).generate_stories("Write the stories", DOCUMENT, "")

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
    result = LangChainProductOwner(scripted(call("Analysis", "1", questions=[]))).analyze_context("Write", DOCUMENT)

    assert result.usage is None


@pytest.mark.parametrize("task", TASKS)
def test_each_task_prompt_names_exactly_its_tools(task):
    system_prompt, tools, _ = TASKS[task]

    for tool in [list_sections, read_section, list_approved_stories]:
        assert (tool.name in system_prompt) == (tool in tools), tool.name


BACKLOG = [{"key": "SCRUM-1", "summary": "Book a room", "description": "As a teacher I want to book a room.", "story_points": None}]


def test_the_product_owner_proposes_the_sprint_goal_from_the_backlog():
    model = scripted(call("SprintGoalAnswer", "1", goal="Teachers can book rooms."))

    goal = LangChainProductOwner(model).propose_goal(BACKLOG, 20, "", None, "").output

    assert goal == "Teachers can book rooms."
    message = model.sent[0][-1].content
    assert "Product goal" not in message
    assert "Capacity of the team: 20 story points." in message
    assert "[SCRUM-1] Book a room" in message
    assert "previous goal" not in message


def test_the_sprint_goal_is_asked_with_the_product_goal():
    model = scripted(call("SprintGoalAnswer", "1", goal="Teachers can book rooms."))

    LangChainProductOwner(model).propose_goal(BACKLOG, 20, "Teachers book rooms on their own.", None, "")

    assert model.sent[0][-1].content.startswith("Product goal:\nTeachers book rooms on their own.\n\nCapacity")


def test_the_product_owner_sees_its_previous_goal_and_the_feedback():
    model = scripted(call("SprintGoalAnswer", "1", goal="Teachers can book."))

    LangChainProductOwner(model).propose_goal(BACKLOG, 20, "", "Everything.", "The human replied:\nA shorter goal")

    message = model.sent[0][-1].content
    assert "Your previous goal:\nEverything." in message
    assert message.endswith("Feedback on your previous goal:\nThe human replied:\nA shorter goal")


def test_the_product_owner_chooses_the_stories_for_the_approved_goal():
    model = scripted(call("CandidatesAnswer", "1", candidates=["SCRUM-1"]))

    owner = LangChainProductOwner(model)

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

    keys = LangChainProductOwner(model, jira=jira, project_key="SCRUM").publish_stories([new, refined]).output

    assert keys == {"US-1": "SCRUM-9", "US-2": "SCRUM-4"}
    assert calls[0][0] == "createJiraIssue"
    assert tool_results(model) == ["Created SCRUM-9."]
    message = model.sent[0][-1].content
    assert "[US-1] new\nSummary: Como teacher, quiero to book a room\nDescription:\n[US-1]" in message
    assert "[US-2] update SCRUM-4\n" in message


def test_without_jira_the_product_owner_cannot_publish():
    with pytest.raises(RuntimeError, match="no Jira project"):
        LangChainProductOwner(scripted()).publish_stories([new_story(1, DRAFT)])


def test_the_candidates_cannot_be_empty():
    model = scripted(
        call("CandidatesAnswer", "1", candidates=[" "]),
        call("CandidatesAnswer", "2", candidates=["SCRUM-1"]),
    )

    candidates = LangChainProductOwner(model).propose_candidates(BACKLOG, "Teachers can book.", 20, None, "").output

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
