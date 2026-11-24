from langgraph.types import interrupt

from agent_flow.application.ports import ProductOwner
from agent_flow.domain.story import (
    APPROVED,
    NEEDS_HUMAN_VALIDATION,
    UserStory,
    has_new_feedback,
    is_client_question,
    is_unknown_answer,
    new_story,
    review_decision,
    update_story,
)
from agent_flow.infrastructure.orchestration.langgraph.workflows.user_stories import prompts
from agent_flow.infrastructure.orchestration.langgraph.workflows.user_stories.state import (
    AddState,
    GenerateState,
    ReviewState,
)


def approved_stories(state: ReviewState) -> list[UserStory]:
    """The approved stories the Product Owner keeps in mind: the backlog's and this run's.

    A backlog story refined in this run counts only in its new version.
    """
    reviewing = {story["id"] for story in state["in_review"]}
    stories = [story for story in state["existing_stories"] if story["id"] not in reviewing] + state["in_review"]
    return [story for story in stories if story["status"] == APPROVED]


def make_analyze_context(product_owner: ProductOwner):
    def analyze_context(state: GenerateState):
        return {"questions": product_owner.analyze_context(state["instruction"], state["context"])}

    return analyze_context


def ask_human(state: GenerateState):
    answers = interrupt(prompts.questions_message(state["questions"]))
    return {"context": state["context"] + prompts.answers_section(state["questions"], answers)}


def make_generate_stories(product_owner: ProductOwner):
    def generate_stories(state: GenerateState):
        drafts = product_owner.generate_stories(state["instruction"], state["context"])
        return {"in_review": [new_story(number, draft) for number, draft in enumerate(drafts, start=1)]}

    return generate_stories


def answer_question(state: ReviewState):
    index = state["current_index"]
    story = state["in_review"][index]
    question = story["open_questions"][0]
    reply = interrupt(prompts.question_message(story, question))
    remaining = story["open_questions"][1:]

    if is_unknown_answer(reply):
        changes = {"open_questions": remaining, "client_questions": story["client_questions"] + [question]}
    else:
        changes = {"open_questions": remaining, "answers": story["answers"] + [f"Q: {question}\nA: {reply}"]}

    return {"in_review": update_story(state["in_review"], index, changes)}


def make_review_story(max_refinements):
    def review_story(state: ReviewState):
        index = state["current_index"]
        story = state["in_review"][index]
        reply = interrupt(prompts.review_message(story, index + 1, len(state["in_review"])))
        feedback_history = story["feedback_history"] + [reply]

        status = review_decision(reply, story["refinements"], max_refinements)
        if status is None:
            return {"in_review": update_story(state["in_review"], index, {"feedback_history": feedback_history})}

        changes = {"status": status}
        if status == NEEDS_HUMAN_VALIDATION:
            changes["feedback_history"] = feedback_history
        return {"in_review": update_story(state["in_review"], index, changes), "current_index": index + 1}

    return review_story


def make_refine_story(product_owner: ProductOwner):
    def refine_story(state: ReviewState):
        index = state["current_index"]
        story = state["in_review"][index]
        approved = approved_stories(state)
        new_answers = story["answers"][story["applied_answers"]:]
        new_feedback = story["feedback_history"][-1] if has_new_feedback(story) else ""

        draft = product_owner.refine_story(
            state["instruction"], state["context"], story, approved, new_answers, new_feedback
        )
        open_questions = [q for q in draft["open_questions"] if not is_client_question(q, story["client_questions"])]
        changes = {
            **draft,
            "open_questions": open_questions,
            "refinements": story["refinements"] + (1 if has_new_feedback(story) else 0),
            "applied_answers": len(story["answers"]),
        }
        return {"in_review": update_story(state["in_review"], index, changes)}

    return refine_story


def make_add_story(product_owner: ProductOwner):
    def add_story(state: AddState):
        draft = product_owner.add_story(
            state["instruction"], state["context"], approved_stories(state), state["request"]
        )
        return {"in_review": [new_story(len(state["existing_stories"]) + 1, draft)]}

    return add_story
