from langgraph.graph import END, START, StateGraph

from agent_flow.domain.outcomes import REPO_READY
from agent_flow.infrastructure.orchestration.langgraph.records import Recorded, split_records
from agent_flow.infrastructure.orchestration.langgraph.workflows.development import (
    DevelopmentState,
    initial_development_state,
)
from agent_flow.infrastructure.orchestration.langgraph.workflows.repo_preparation import (
    RepoPreparationState,
    initial_repo_preparation_state,
)


class ImplementationState(Recorded):
    task: str
    outcome: str
    summary: str
    repo_preparation: RepoPreparationState | None
    development: DevelopmentState | None


def initial_implementation_state(task):
    return {
        "task": task,
        "outcome": "",
        "summary": "",
        "repo_preparation": None,
        "development": None,
        "records": [],
    }


def make_repo_preparation_node(repo_preparation_graph):
    def run_repo_preparation(state: ImplementationState):
        result = repo_preparation_graph.invoke(initial_repo_preparation_state(state["task"]))
        repo_preparation, records = split_records(result, "repo_preparation")
        return {
            "repo_preparation": repo_preparation,
            "records": records,
            "outcome": result["outcome"],
            "summary": result["summary"],
        }

    return run_repo_preparation


def make_development_node(development_graph):
    def run_development(state: ImplementationState):
        result = development_graph.invoke(initial_development_state(state["task"]))
        development, records = split_records(result, "development")
        return {"development": development, "records": records, "outcome": result["outcome"], "summary": result["summary"]}

    return run_development


def repo_route(state: ImplementationState):
    if state["outcome"] == REPO_READY:
        return "development"
    return END


def build_implementation_graph(repo_preparation_graph, development_graph, checkpointer):
    builder = StateGraph(ImplementationState)

    builder.add_node("prepare_repo", make_repo_preparation_node(repo_preparation_graph))
    builder.add_node("development", make_development_node(development_graph))

    builder.add_edge(START, "prepare_repo")
    builder.add_conditional_edges("prepare_repo", repo_route, ["development", END])
    builder.add_edge("development", END)

    return builder.compile(checkpointer=checkpointer)
