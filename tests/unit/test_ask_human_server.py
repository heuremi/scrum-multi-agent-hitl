import asyncio

import pytest
from mcp.server.mcpserver.exceptions import ToolError

from agent_flow.infrastructure.agents.developer.opencode.ask_human import (
    ONE_CALL,
    QUESTIONS_SENT,
    sent_questions,
    too_many,
)
from agent_flow.infrastructure.agents.developer.opencode.ask_human_server import make_ask_human, make_server
from agent_flow.infrastructure.agents.human_questions import HumanQuestion, QuestionOption


def question(text="Which language?"):
    return HumanQuestion(
        header="Language",
        question=text,
        options=[
            QuestionOption(label="Python", description="A script."),
            QuestionOption(label="Go", description="A binary."),
        ],
    )


def test_the_questions_are_sent_once_per_run():
    ask = make_ask_human(4)
    assert ask([question()]) == QUESTIONS_SENT
    assert ask([question("Which greeting?")]) == ONE_CALL


def test_more_questions_than_are_left_are_not_sent_and_do_not_count():
    ask = make_ask_human(1)
    assert ask([question(), question("Which greeting?")]) == too_many(1)
    assert ask([question()]) == QUESTIONS_SENT


def test_without_questions_left_the_server_offers_no_tool():
    assert asyncio.run(make_server(0).list_tools()) == []


def test_the_tool_takes_one_to_four_questions_with_short_headers():
    [tool] = asyncio.run(make_server(2).list_tools())
    assert tool.name == "ask_human"
    questions = tool.input_schema["properties"]["questions"]
    assert (questions["minItems"], questions["maxItems"]) == (1, 4)


def test_a_question_that_breaks_the_rules_is_an_error_for_the_model():
    arguments = {"questions": [{"header": "A header far too long", "question": "Q?"}]}
    with pytest.raises(ToolError):
        asyncio.run(make_server(2).call_tool("ask_human", arguments))


def test_only_an_accepted_ask_has_sent_questions():
    event = {
        "type": "tool_use",
        "part": {
            "tool": "human_ask_human",
            "state": {
                "status": "completed",
                "output": QUESTIONS_SENT,
                "input": {"questions": [{"header": "Language", "question": "Which?"}]},
            },
        },
    }
    assert sent_questions(event) == [{"header": "Language", "question": "Which?", "options": [], "multi_select": False}]
    refused = {**event, "part": {**event["part"], "state": {**event["part"]["state"], "output": ONE_CALL}}}
    assert sent_questions(refused) is None
    assert sent_questions({"type": "tool_use", "part": {"tool": "read", "state": {"status": "completed"}}}) is None
    assert sent_questions({"type": "tool_use"}) is None
