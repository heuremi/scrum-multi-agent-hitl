from agent_flow.application.ports import ChatModel, Developer
from agent_flow.domain.outcomes import CODE_LIMIT_REACHED, COMMIT_FAILED, COMPLETED, PLAN_LIMIT_REACHED
from agent_flow.infrastructure.orchestration.langgraph.developer_step import developer_step
from agent_flow.infrastructure.orchestration.langgraph.human_review import make_human_review
from agent_flow.infrastructure.orchestration.langgraph.records import run_agent
from agent_flow.infrastructure.orchestration.langgraph.workflows.development import prompts
from agent_flow.infrastructure.orchestration.langgraph.workflows.development.state import DevelopmentState

AGENT = "developer"


def make_planner(developer: Developer, max_questions: int):
    def planner(state: DevelopmentState):
        result, records = developer_step(
            AGENT,
            "plan",
            lambda session, answers, left: developer.plan(state["task"], state["plan_feedback"], session, answers, left),
            state["developer_session"],
            max_questions,
        )
        return {
            "plan": result.output,
            "plan_success": result.success,
            "plan_iterations": state["plan_iterations"] + 1,
            "developer_session": result.session,
            "records": records,
        }

    return planner


def make_coder(developer: Developer, max_questions: int):
    def coder(state: DevelopmentState):
        result, records = developer_step(
            AGENT,
            "code",
            lambda session, answers, left: developer.code(state["task"], state["code_feedback"], session, answers, left),
            state["developer_session"],
            max_questions,
        )
        return {
            "coder_output": result.output,
            "code_success": result.success,
            "code_iterations": state["code_iterations"] + 1,
            "developer_session": result.session,
            "records": records,
        }

    return coder


def make_plan_review(classifier: ChatModel):
    return make_human_review(
        lambda state: prompts.plan_review_question(state["plan"]),
        approved_key="plan_approved",
        feedback_key="plan_feedback",
        classifier=classifier,
        stage="plan",
    )


def make_code_review(classifier: ChatModel):
    def question(state: DevelopmentState):
        return prompts.code_review_question(state["coder_output"], state["code_success"])

    return make_human_review(
        question, approved_key="code_approved", feedback_key="code_feedback", classifier=classifier, stage="code"
    )


def make_completed(developer: Developer):
    def completed(state: DevelopmentState):
        result, record = run_agent(AGENT, "commit", lambda: developer.commit(state["developer_session"]))
        if result.success:
            outcome, summary = COMPLETED, f"The plan and the code were approved. Pull request: {result.pull_request}\n\n"
        else:
            outcome = COMMIT_FAILED
            summary = "The plan and the code were approved, but they were not delivered in a pull request.\n\n"
        return {
            "outcome": outcome,
            "summary": summary + result.output,
            "pull_request": result.pull_request,
            "developer_session": result.session,
            "records": [record],
        }

    return completed


def make_badly_specified(max_iterations):
    def badly_specified(state: DevelopmentState):
        return {
            "outcome": PLAN_LIMIT_REACHED,
            "summary": f"The plan was not approved after {max_iterations} tries. The task may be badly specified.",
        }

    return badly_specified


def make_review_limit_reached(max_iterations):
    def review_limit_reached(state: DevelopmentState):
        return {
            "outcome": CODE_LIMIT_REACHED,
            "summary": f"The code was not approved after {max_iterations} reviews.",
        }

    return review_limit_reached
