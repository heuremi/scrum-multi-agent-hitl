"""The tool the Product Owner uses to ask the human while it works, like a form.

The model writes each question with a few likely answers; the human chooses one, writes another
answer or says "No sé". Only the question and the answer come back, as text for the model and as
AskedQuestion for the records.
"""

from langchain.tools import ToolRuntime, tool
from langchain_core.messages import AIMessage, ToolMessage

from agent_flow.application.ports import AskHuman
from agent_flow.domain.question import AskedQuestion, answered, format_asked
from agent_flow.infrastructure.agents.human_questions import AskHumanInput, HumanQuestion
from agent_flow.infrastructure.agents.product_owner.langchain.timing import utc_now

ASK_HUMAN = "ask_human"


def make_ask_human(ask: AskHuman, max_questions: int):
    """The ask_human tool; ask shows the questions to the human and may pause the run until they answer.

    A run asks at most max_questions in all: past that, the tool asks nothing and tells the model how many are left.
    Only the first ask_human call of a model turn asks: calls made together cannot see each other's questions.
    Nothing is asked in the turn that already filled the schema: the answer is written, so it would not change.
    """

    @tool(ASK_HUMAN, args_schema=AskHumanInput, response_format="content_and_artifact")
    def ask_human(questions: list[HumanQuestion], runtime: ToolRuntime) -> tuple[str, list[AskedQuestion]]:
        """Ask the human a few questions at once and wait for the answers.

        For each question the human chooses your options, writes another answer, or answers "No sé"
        (they do not know: the client has to answer it later).
        """
        messages = runtime.state["messages"]
        if runtime.state.get("structured_response") is not None:
            return FINISHED, []
        if runtime.tool_call_id != first_ask(messages):
            return ONE_CALL, []
        left = max_questions - len(read_asked(messages))
        if len(questions) > left:
            return too_many(left, max_questions), []
        asked = [question.model_dump() for question in questions]
        pairs = answered(asked, ask(asked), utc_now())
        return format_asked(pairs), pairs

    return ask_human


ONE_CALL = "Nothing was asked: put all your questions in a single ask_human call."
FINISHED = "Nothing was asked: you already gave your answer in this turn."


def first_ask(messages) -> str | None:
    """The id of the first ask_human call of the model's last turn.

    The turn may be followed by the schema's own tool message, so it is the last model message, not the last message.
    """
    turn = next(message for message in reversed(messages) if isinstance(message, AIMessage))
    return next((call["id"] for call in turn.tool_calls if call["name"] == ASK_HUMAN), None)


def too_many(left: int, max_questions: int) -> str:
    return (
        f"Nothing was asked: only {left} of your {max_questions} questions are left."
        " Ask only the most important ones, or finish with what you know."
    )


def read_asked(messages) -> list[AskedQuestion]:
    """The questions the agent asked in its run and the human's answers, in order."""
    return [
        pair
        for message in messages
        if isinstance(message, ToolMessage) and message.name == ASK_HUMAN and message.artifact
        for pair in message.artifact
    ]
