from langgraph.types import interrupt

from agent_flow.application.ports import ProductOwner, StoryTracker
from agent_flow.domain.outcomes import COMPLETED
from agent_flow.domain.story import (
    APPROVED,
    NEEDS_HUMAN_VALIDATION,
    format_story,
    has_new_feedback,
    is_client_question,
    is_no,
    is_unknown_answer,
    new_story,
    review_decision,
    update_story,
)
from agent_flow.infrastructure.orchestration.langgraph.workflows.user_stories import prompts
from agent_flow.infrastructure.orchestration.langgraph.workflows.user_stories.state import UserStoriesState


def search_context(context):
    return context


def prepare_context(state: UserStoriesState):
    return {"context": search_context(state["context"])}


def make_analyze_context(product_owner: ProductOwner):
    def analyze_context(state: UserStoriesState):
        return {"questions": product_owner.analyze_context(state["instruction"], state["context"])}

    return analyze_context


def ask_human(state: UserStoriesState):
    answers = interrupt(prompts.questions_message(state["questions"]))
    return {"context": state["context"] + prompts.answers_section(state["questions"], answers)}


def make_generate_stories(product_owner: ProductOwner):
    def generate_stories(state: UserStoriesState):
        drafts = product_owner.generate_stories(state["instruction"], state["context"])
        return {"stories": [new_story(number, draft) for number, draft in enumerate(drafts, start=1)]}

    return generate_stories


def answer_question(state: UserStoriesState):
    index = state["current_index"]
    story = state["stories"][index]
    question = story["open_questions"][0]
    reply = interrupt(prompts.question_message(story, question))
    remaining = story["open_questions"][1:]

    if is_unknown_answer(reply):
        changes = {"open_questions": remaining, "client_questions": story["client_questions"] + [question]}
    else:
        changes = {"open_questions": remaining, "answers": story["answers"] + [f"Q: {question}\nA: {reply}"]}

    return {"stories": update_story(state["stories"], index, changes)}


def make_review_story(max_refinements):
    def review_story(state: UserStoriesState):
        index = state["current_index"]
        story = state["stories"][index]
        reply = interrupt(prompts.review_message(story, index + 1, len(state["stories"])))
        feedback_history = story["feedback_history"] + [reply]

        status = review_decision(reply, story["refinements"], max_refinements)
        if status is None:
            return {"stories": update_story(state["stories"], index, {"feedback_history": feedback_history})}

        changes = {"status": status}
        if status == NEEDS_HUMAN_VALIDATION:
            changes["feedback_history"] = feedback_history
        return {"stories": update_story(state["stories"], index, changes), "current_index": index + 1}

    return review_story


def make_refine_story(product_owner: ProductOwner):
    def refine_story(state: UserStoriesState):
        index = state["current_index"]
        story = state["stories"][index]
        approved = [s for s in state["stories"] if s["status"] == APPROVED]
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
        return {"stories": update_story(state["stories"], index, changes)}

    return refine_story


def ask_missing_story(state: UserStoriesState):
    reply = interrupt(prompts.MISSING_STORY_MESSAGE)
    if is_no(reply):
        return {"missing_story_request": ""}
    return {"missing_story_request": reply}


def make_add_story(product_owner: ProductOwner):
    def add_story(state: UserStoriesState):
        approved = [s for s in state["stories"] if s["status"] == APPROVED]
        draft = product_owner.add_story(
            state["instruction"], state["context"], approved, state["missing_story_request"]
        )
        story = new_story(len(state["stories"]) + 1, draft)
        return {"stories": state["stories"] + [story], "missing_story_request": ""}

    return add_story


def make_save_stories(tracker: StoryTracker):
    def save_stories(state: UserStoriesState):
        lines = []
        for story in state["stories"]:
            if story["status"] == APPROVED:
                key = tracker.create_story(story["i_want"], format_story(story))
                lines.append(f"{story['id']}: saved as {key}")
            else:
                lines.append(f"{story['id']}: {story['status']} (not saved)")
        return {"outcome": COMPLETED, "summary": "\n".join(lines)}

    return save_stories
