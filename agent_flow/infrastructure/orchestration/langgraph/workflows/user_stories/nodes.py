from langgraph.types import interrupt

from agent_flow.application.ports import ProductOwner
from agent_flow.domain.product_goal import PRODUCT_GOAL, GoalReview, product_goal_review
from agent_flow.domain.records import answer_record, proposal_record, review_record, story_review_record
from agent_flow.domain.story import (
    APPROVED,
    NEEDS_HUMAN_VALIDATION,
    UserStory,
    approved_context,
    has_new_feedback,
    is_client_question,
    is_unknown_answer,
    new_story,
    next_story_number,
    review_decision,
    update_story,
)
from agent_flow.infrastructure.orchestration.langgraph.records import now, run_agent
from agent_flow.infrastructure.orchestration.langgraph.workflows.user_stories import prompts
from agent_flow.infrastructure.orchestration.langgraph.workflows.user_stories.state import (
    AddState,
    GenerateState,
    ReviewState,
    UserStoriesState,
)

PRODUCT_OWNER = "product_owner"


def make_analyze_context(product_owner: ProductOwner):
    """The Product Owner asks the human what the context is missing; the answers join the context."""

    def analyze_context(state: GenerateState):
        result, run = run_agent(
            PRODUCT_OWNER,
            "analyze_context",
            lambda: product_owner.analyze_context(state["instruction"], state["context"]),
        )
        if not result.asked:
            return {"records": [run]}
        answers = [answer_record(None, [asked["question"]], asked["answer"], asked["at"]) for asked in result.asked]
        return {"context": state["context"] + prompts.answers_section(result.asked), "records": [run, *answers]}

    return analyze_context


def make_propose_product_goal(product_owner: ProductOwner):
    def propose_product_goal(state: GenerateState):
        previous = state["product_goal"] or None
        feedback = state["product_goal_feedback"]
        result, run = run_agent(
            PRODUCT_OWNER,
            "propose_product_goal",
            lambda: product_owner.propose_product_goal(state["instruction"], state["context"], previous, feedback),
        )
        refinements = state["product_goal_refinements"] + (0 if previous is None else 1)
        proposal = proposal_record(
            PRODUCT_OWNER, PRODUCT_GOAL, refinements + 1, None, {"product_goal": result.output}, [], now()
        )
        return {"product_goal": result.output, "product_goal_refinements": refinements, "records": [run, proposal]}

    return propose_product_goal


def review_product_goal(state: GenerateState):
    """The human approves the goal or gives feedback; after the last refinement, a reply is the goal itself."""
    reply = interrupt(prompts.product_goal_message(state["product_goal"], state["product_goal_refinements"]))
    decision = product_goal_review(reply, state["product_goal_refinements"])
    approved = decision == GoalReview.APPROVED
    record = review_record(PRODUCT_GOAL, now(), approved, "" if approved else reply)
    match decision:
        case GoalReview.APPROVED:
            return {"product_goal_approved": True, "records": [record]}
        case GoalReview.WRITTEN_BY_HUMAN:
            return {"product_goal": reply.strip(), "product_goal_approved": True, "records": [record]}
        case GoalReview.REFINE:
            return {"product_goal_feedback": reply, "records": [record]}


def make_generate_stories(product_owner: ProductOwner):
    def generate_stories(state: GenerateState):
        result, run = run_agent(
            PRODUCT_OWNER,
            "generate_stories",
            lambda: product_owner.generate_stories(state["instruction"], state["context"], state["product_goal"]),
        )
        stories = [new_story(number, draft) for number, draft in enumerate(result.output, start=1)]
        return {"in_review": stories, "records": [run]}

    return generate_stories


def answer_question(state: ReviewState):
    index = state["current_index"]
    story = state["in_review"][index]
    question = story["open_questions"][0]
    reply = interrupt(prompts.question_message(story, question))
    record = answer_record(story["id"], [question], reply, now())
    remaining = story["open_questions"][1:]

    if is_unknown_answer(reply):
        changes = {"open_questions": remaining, "client_questions": story["client_questions"] + [question]}
    else:
        changes = {"open_questions": remaining, "answers": story["answers"] + [f"Q: {question}\nA: {reply}"]}

    return {"in_review": update_story(state["in_review"], index, changes), "records": [record]}


def make_review_story(max_refinements):
    def review_story(state: ReviewState):
        index = state["current_index"]
        story = state["in_review"][index]
        reply = interrupt(prompts.review_message(story, index + 1, len(state["in_review"])))
        answered_at = now()
        feedback_history = story["feedback_history"] + [reply]

        status = review_decision(reply, story["refinements"], max_refinements)
        record = story_review_record(story["id"], status, reply, answered_at)
        if status is None:
            changes = {"feedback_history": feedback_history}
            return {"in_review": update_story(state["in_review"], index, changes), "records": [record]}

        changes = {"status": status}
        if status == NEEDS_HUMAN_VALIDATION:
            changes["feedback_history"] = feedback_history
        return {
            "in_review": update_story(state["in_review"], index, changes),
            "current_index": index + 1,
            "records": [record],
        }

    return review_story


def make_refine_story(product_owner: ProductOwner):
    def refine_story(state: ReviewState):
        index = state["current_index"]
        story = state["in_review"][index]
        approved = approved_context(state["existing_stories"], state["in_review"])
        new_answers = story["answers"][story["applied_answers"]:]
        new_feedback = story["feedback_history"][-1] if has_new_feedback(story) else ""

        result, run = run_agent(
            PRODUCT_OWNER,
            "refine_story",
            lambda: product_owner.refine_story(
                state["instruction"],
                state["context"],
                state["product_goal"],
                story,
                approved,
                new_answers,
                new_feedback,
            ),
        )
        draft = result.output
        open_questions = [q for q in draft["open_questions"] if not is_client_question(q, story["client_questions"])]
        changes = {
            **draft,
            "open_questions": open_questions,
            "refinements": story["refinements"] + (1 if has_new_feedback(story) else 0),
            "applied_answers": len(story["answers"]),
        }
        return {"in_review": update_story(state["in_review"], index, changes), "records": [run]}

    return refine_story


def make_add_story(product_owner: ProductOwner):
    def add_story(state: AddState):
        approved = approved_context(state["existing_stories"], state["in_review"])
        result, run = run_agent(
            PRODUCT_OWNER,
            "add_story",
            lambda: product_owner.add_story(
                state["instruction"], state["context"], state["product_goal"], approved, state["request"]
            ),
        )
        return {"in_review": [new_story(next_story_number(state["existing_stories"]), result.output)], "records": [run]}

    return add_story


def make_publish_stories(product_owner: ProductOwner):
    """The Product Owner publishes the approved stories; the human already approved them, so nobody reviews this step."""

    def publish_stories(state: UserStoriesState):
        stories = stories_to_publish(state["existing_stories"], state["in_review"])
        if not stories:
            return {"published": {}}
        result, run = run_agent(PRODUCT_OWNER, "publish_stories", lambda: product_owner.publish_stories(stories))
        asked = {story["id"] for story in stories}
        published = {story_id: key for story_id, key in result.output.items() if story_id in asked}
        return {"published": published, "records": [run]}

    return publish_stories


def stories_to_publish(existing: list[UserStory], in_review: list[UserStory]) -> list[UserStory]:
    """The approved stories of the run, and the approved ones a previous run left without a key."""
    approved = [story for story in in_review if story["status"] == APPROVED]
    replaced = {story["id"] for story in approved}
    left_out = [
        story for story in existing
        if story["status"] == APPROVED and not story["tracker_key"] and story["id"] not in replaced
    ]
    return approved + left_out
