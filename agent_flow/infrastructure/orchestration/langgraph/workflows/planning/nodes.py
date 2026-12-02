from datetime import date

from agent_flow.application.ports import ChatModel, Developer, ProductOwner
from agent_flow.domain.agent_run import AgentResult
from agent_flow.domain.outcomes import COMPLETED, PLANNING_LIMIT_REACHED
from agent_flow.domain.records import proposal_record
from agent_flow.domain.sprint_plan import candidate_problems, goal_problems, selection_problems, task_problems
from agent_flow.infrastructure.orchestration.langgraph.developer_step import developer_step
from agent_flow.infrastructure.orchestration.langgraph.human_review import make_human_review
from agent_flow.infrastructure.orchestration.langgraph.records import now, run_agent
from agent_flow.infrastructure.orchestration.langgraph.workflows.planning import answers, prompts
from agent_flow.infrastructure.orchestration.langgraph.workflows.planning.state import (
    PlanningState,
    candidate_items,
    current_story,
    sprint_plan,
)

PRODUCT_OWNER = "product_owner"
DEVELOPER = "developer"

# Steps of the planning, as the records name them.
GOAL = "goal"
CANDIDATES = "candidates"
SELECTION = "selection"
TASKS = "tasks"
PUBLISH = "publish"


class AgentFailed(RuntimeError):
    """The agent did not finish its run: the step stops and can be retried."""


def make_goal_proposer(product_owner: ProductOwner):
    def propose_goal(state: PlanningState):
        result, run = run_agent(
            PRODUCT_OWNER,
            "propose_goal",
            lambda: product_owner.propose_goal(
                state["backlog"],
                state["capacity"],
                state["product_goal"],
                state["goal"],
                feedback(state, "goal_iterations", "goal_feedback"),
            ),
        )
        goal = result.output
        problems = goal_problems(goal)
        iteration = state["goal_iterations"] + 1
        return {
            "goal": goal,
            "goal_iterations": iteration,
            "problems": problems,
            "records": [run, proposal_record(PRODUCT_OWNER, GOAL, iteration, None, {"goal": goal}, problems, now())],
        }

    return propose_goal


def make_candidates_proposer(product_owner: ProductOwner):
    def propose_candidates(state: PlanningState):
        result, run = run_agent(
            PRODUCT_OWNER,
            "propose_candidates",
            lambda: product_owner.propose_candidates(
                state["backlog"],
                state["goal"],
                state["capacity"],
                state["candidates"],
                feedback(state, "candidates_iterations", "candidates_feedback"),
            ),
        )
        candidates = result.output
        problems = candidate_problems(candidates, state["backlog"])
        iteration = state["candidates_iterations"] + 1
        return {
            "candidates": candidates,
            "candidates_iterations": iteration,
            "problems": problems,
            "records": [
                run,
                proposal_record(PRODUCT_OWNER, CANDIDATES, iteration, None, {"candidates": candidates}, problems, now()),
            ],
        }

    return propose_candidates


def make_estimator(developer: Developer, max_questions: int):
    def estimate(state: PlanningState):
        candidates = candidate_items(state)
        human_feedback = feedback(state, "selection_iterations", "selection_feedback")
        result, records = developer_step(
            DEVELOPER,
            "estimate",
            lambda session, asked, left: checked(
                developer.estimate(state["goal"], candidates, state["capacity"], human_feedback, session, asked, left)
            ),
            state["developer_session"],
            max_questions,
        )
        selection, notes, problems = answers.read_selection(result.output)
        if selection is not None:
            problems = selection_problems(selection, [item["key"] for item in candidates], state["capacity"])
        iteration = state["selection_iterations"] + 1
        return {
            "selection": selection,
            "selection_notes": notes,
            "selection_iterations": iteration,
            "problems": problems,
            "developer_session": result.session,
            "records": [
                *records,
                proposal_record(DEVELOPER, SELECTION, iteration, None, dict(selection or {}), problems, now()),
            ],
        }

    return estimate


def make_task_writer(developer: Developer, max_questions: int):
    def break_down(state: PlanningState):
        story = current_story(state)
        points = state["selection"]["story_points"][story["key"]]
        human_feedback = feedback(state, "task_iterations", "task_feedback")
        result, records = developer_step(
            DEVELOPER,
            "break_down",
            lambda session, asked, left: checked(developer.break_down(story, points, human_feedback, session, asked, left)),
            state["developer_session"],
            max_questions,
        )
        tasks, notes, problems = answers.read_tasks(result.output)
        if tasks is not None:
            problems = task_problems(tasks)
        iteration = state["task_iterations"] + 1
        return {
            "tasks": tasks or [],
            "task_notes": notes,
            "task_iterations": iteration,
            "problems": problems,
            "developer_session": result.session,
            "records": [
                *records,
                proposal_record(DEVELOPER, TASKS, iteration, story["key"], {"tasks": tasks or []}, problems, now()),
            ],
        }

    return break_down


def make_publisher(developer: Developer):
    """The Developer publishes the approved plan; the human already approved it, so nobody reviews this step."""

    def publish(state: PlanningState):
        result, run = run_agent(
            DEVELOPER,
            PUBLISH,
            lambda: developer.publish_sprint(
                sprint_plan(state),
                state["sprint_name"],
                date.fromisoformat(state["sprint_start"]),
                date.fromisoformat(state["sprint_end"]),
                publish_feedback(state),
                state["developer_session"],
            ),
        )
        check_success(result)
        publication, notes, problems = answers.read_publication(result.output)
        iteration = state["publish_iterations"] + 1
        return {
            "publication": publication,
            "publish_notes": notes,
            "publish_iterations": iteration,
            "problems": problems,
            "developer_session": result.session,
            "records": [run, proposal_record(DEVELOPER, PUBLISH, iteration, None, dict(publication or {}), problems, now())],
        }

    return publish


def make_goal_review(classifier: ChatModel):
    return make_human_review(
        prompts.goal_question, approved_key="goal_approved", feedback_key="goal_feedback", classifier=classifier, stage=GOAL
    )


def make_candidates_review(classifier: ChatModel):
    return make_human_review(
        prompts.candidates_question,
        approved_key="candidates_approved",
        feedback_key="candidates_feedback",
        classifier=classifier,
        stage=CANDIDATES,
    )


def make_selection_review(classifier: ChatModel):
    return make_human_review(
        prompts.selection_question,
        approved_key="selection_approved",
        feedback_key="selection_feedback",
        classifier=classifier,
        stage=SELECTION,
    )


def make_tasks_review(classifier: ChatModel):
    return make_human_review(
        prompts.tasks_question, approved_key="tasks_approved", feedback_key="task_feedback", classifier=classifier, stage=TASKS
    )


def next_story(state: PlanningState):
    """Keep the approved tasks and move to the next selected story."""
    story = current_story(state)
    return {
        "approved_tasks": {**state["approved_tasks"], story["key"]: state["tasks"]},
        "story_index": state["story_index"] + 1,
        "tasks": [],
        "task_notes": "",
        "task_feedback": "",
        "task_iterations": 0,
        "tasks_approved": False,
        "problems": [],
    }


def completed(state: PlanningState):
    publication = state["publication"]
    tasks = sum(len(story_tasks) for story_tasks in publication["stories"].values())
    summary = (
        f"The sprint plan was approved and the Developer published it as sprint {publication['sprint_id']} "
        f"(stories: {len(publication['stories'])}, tasks: {tasks}). Check it in the story tracker."
    )
    if state["publish_notes"]:
        summary += "\n\nNotes from the Developer:\n" + state["publish_notes"]
    return {"outcome": COMPLETED, "summary": summary}


def make_limit_reached(max_iterations: int):
    def limit_reached(state: PlanningState):
        if not state["goal_approved"]:
            step = "The sprint goal was"
        elif not state["candidates_approved"]:
            step = "The candidate stories were"
        elif not state["selection_approved"]:
            step = "The selection of stories was"
        elif state["story_index"] < len(state["selection"]["selected"]):
            step = f"The tasks of {current_story(state)['key']} were"
        else:
            summary = (
                f"The Developer could not publish the sprint after {max_iterations} tries. "
                "Check the story tracker: part of the sprint may be published."
            )
            return {"outcome": PLANNING_LIMIT_REACHED, "summary": summary}
        return {"outcome": PLANNING_LIMIT_REACHED, "summary": f"{step} not approved after {max_iterations} tries."}

    return limit_reached


def feedback(state: PlanningState, iterations_key: str, human_feedback_key: str) -> str:
    """What the agent hears before proposing again: the human's last reply and the problems the rules found."""
    if state[iterations_key] == 0:
        return ""
    parts = []
    if state[human_feedback_key]:  # kept until the step ends: the Product Owner has no memory between calls
        parts.append(prompts.human_feedback(state[human_feedback_key]))
    if state["problems"]:
        parts.append(prompts.problems_feedback(state["problems"]))
    return "\n\n".join(parts)


def publish_feedback(state: PlanningState) -> str:
    """Nobody reviews the publication, so the Developer only hears what is wrong with its last answer."""
    if state["publish_iterations"] == 0:
        return ""
    return prompts.problems_feedback(state["problems"])


def check_success(result: AgentResult) -> None:
    if not result.success:
        raise AgentFailed(f"The developer agent failed: {result.output}")


def checked(result: AgentResult[str]) -> AgentResult[str]:
    """Raise inside the Developer's run: a failed run kept by developer_step would be repeated on every retry."""
    check_success(result)
    return result
