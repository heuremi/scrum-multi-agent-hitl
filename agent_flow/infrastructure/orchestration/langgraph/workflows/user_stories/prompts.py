from agent_flow.domain.product_goal import MAX_PRODUCT_GOAL_REFINEMENTS
from agent_flow.domain.question import AskedQuestion, format_asked
from agent_flow.domain.story import format_story

PRODUCT_OWNER_ASKS = "The Product Owner needs your answers to go on."
REVIEW_OPTIONS = 'Reply "aprobar" to approve it, "rechazar" to reject it, or write your feedback to refine it.'
PRODUCT_GOAL_OPTIONS = 'Reply "aprobar" to approve it, or write your feedback so the Product Owner proposes it again.'
LAST_PRODUCT_GOAL_OPTIONS = (
    'This was the last proposal. Reply "aprobar" to keep it, or write the product goal you want: your reply will be the product goal.'
)


def product_goal_message(goal, refinements):
    options = LAST_PRODUCT_GOAL_OPTIONS if refinements >= MAX_PRODUCT_GOAL_REFINEMENTS else PRODUCT_GOAL_OPTIONS
    return "The Product Owner proposes this product goal:\n" + goal + "\n\n" + options


ANSWERS_HEADING = "## Questions answered by the human"


def with_answers(context: str, asked: list[AskedQuestion]) -> str:
    """The context with the human's new answers at the end, in the one section that keeps them all."""
    if not asked:
        return context
    separator = "\n\n" if ANSWERS_HEADING in context else f"\n\n{ANSWERS_HEADING}\n"
    return context + separator + format_asked(asked)


def review_message(story, number, total):
    return f"Story {number} of {total}\n\n" + format_story(story) + "\n\n" + REVIEW_OPTIONS
