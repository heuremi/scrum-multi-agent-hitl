"""What the Product Owner agent is told.

The system prompt is the task (system_prompts/*.md, with the quality rules) plus how to use the tools.
The message only carries what changes on every call; the agent reads the rest with its tools.
There is no answer format here: response_format gives it to the model.

Sources of the quality rubric in system_prompts/story_rules.md:
- The choice of INVEST + ISO/IEC/IEEE 29148:2011 comes from musr (https://github.com/hkhoa-ng/musr),
  whose prompts name both. The definitions are ours.
- INVEST: Wake, B. (2003). "INVEST in Good Stories, and SMART Tasks". xp123.com
- ISO/IEC/IEEE 29148:2011, clause 5.2.5 "Characteristics of individual requirements".
  The standard describes requirements; here it is applied to acceptance criteria (our adaptation).
  Definitions are paraphrased from memory and not yet checked against the standard's text.
"""

from pathlib import Path

from agent_flow.domain.definition_of_done import load_definition_of_done
from agent_flow.domain.question import MAX_OPTIONS, MAX_QUESTIONS_PER_CALL, MIN_OPTIONS
from agent_flow.domain.sprint_plan import BacklogItem, format_backlog_item
from agent_flow.domain.story import UserStory, format_story, numbered

SYSTEM_PROMPTS = Path(__file__).parent / "system_prompts"


def load_prompt(name: str) -> str:
    return (SYSTEM_PROMPTS / f"{name}.md").read_text(encoding="utf-8")


NOT_TO_ASK = load_prompt("not_to_ask").strip()
ASK_RULES = load_prompt("ask_rules").strip()
STORY_RULES = (
    load_prompt("story_rules")
    .replace("{{NOT_TO_ASK}}", NOT_TO_ASK)
    .replace("{{ASK_RULES}}", ASK_RULES)
    .replace("{{DEFINITION_OF_DONE}}", load_definition_of_done().strip())
)

READ_CONTEXT = (
    "- The context document is not in the message. Call list_sections, "
    "then read_section for every section you need.\n"
    "- Read each section only once: what you read stays in this conversation.\n"
    "- Never write about a section you did not read.\n"
    "- If list_sections shows answers from the human, always read them: they complete or correct the rest.\n"
)
READ_APPROVED = "- Call list_approved_stories to see the approved stories before you write.\n"


def with_tools(prompt: str, *guides: str) -> str:
    return prompt.rstrip("\n") + "\n\nHow to use your tools:\n" + "".join(guides)


def with_limits(prompt: str, max_questions: int) -> str:
    """The prompt of a task that asks the human, with the limits of ask_human; max_questions is the total of a run."""
    return (
        prompt.replace("{{MAX_QUESTIONS}}", str(max_questions))
        .replace("{{MAX_QUESTIONS_PER_CALL}}", str(MAX_QUESTIONS_PER_CALL))
        .replace("{{MIN_OPTIONS}}", str(MIN_OPTIONS))
        .replace("{{MAX_OPTIONS}}", str(MAX_OPTIONS))
    )


ANALYZE = load_prompt("analyze").replace("{{NOT_TO_ASK}}", NOT_TO_ASK).replace("{{ASK_RULES}}", ASK_RULES)
GENERATE = load_prompt("generate").replace("{{STORY_RULES}}", STORY_RULES)
REFINE = load_prompt("refine").replace("{{STORY_RULES}}", STORY_RULES)
ADD_STORY = load_prompt("add_story").replace("{{STORY_RULES}}", STORY_RULES)


def analyze_system(max_questions: int) -> str:
    return with_tools(with_limits(ANALYZE, max_questions), READ_CONTEXT)


def generate_system(max_questions: int) -> str:
    return with_tools(with_limits(GENERATE, max_questions), READ_CONTEXT)


def refine_system(max_questions: int) -> str:
    return with_tools(with_limits(REFINE, max_questions), READ_CONTEXT, READ_APPROVED)


def add_story_system(max_questions: int) -> str:
    return with_tools(with_limits(ADD_STORY, max_questions), READ_CONTEXT, READ_APPROVED)


PROPOSE_PRODUCT_GOAL_SYSTEM = with_tools(load_prompt("propose_product_goal"), READ_CONTEXT)
# No tools for the sprint planning tasks: the backlog is in the message.
PROPOSE_GOAL_SYSTEM = load_prompt("propose_goal")
PROPOSE_CANDIDATES_SYSTEM = load_prompt("propose_candidates")
# The publish task names its Jira tools in its own prompt.
PUBLISH_SYSTEM = load_prompt("publish")


def task_message(instruction: str, product_goal: str = "") -> str:
    message = f"Instruction from the student:\n{instruction}"
    if product_goal:
        message += "\n\nProduct goal:\n" + product_goal
    return message


def propose_product_goal_message(instruction: str, previous: str | None, feedback: str) -> str:
    message = task_message(instruction)
    if previous is not None:
        message += "\n\nYour previous product goal:\n" + previous
    if feedback:
        message += "\n\nFeedback on your previous product goal:\n" + feedback
    return message


def refine_message(instruction: str, product_goal: str, story: UserStory, new_feedback: str) -> str:
    """The story to refine, the human's new feedback (the last of its history) and the feedback already applied."""
    return (
        task_message(instruction, product_goal)
        + "\n\nStory to refine:\n" + format_story(story)
        + "\n\nNew feedback:\n" + new_feedback
        + "\n\nPrevious feedback (already applied):\n" + (numbered(story["feedback_history"][:-1]) or "(none)")
    )


def add_story_message(instruction: str, product_goal: str, request: str) -> str:
    return task_message(instruction, product_goal) + "\n\nMissing story requested by the human:\n" + request


def backlog_message(backlog: list[BacklogItem], capacity: int) -> str:
    return f"Capacity of the team: {capacity} story points.\n\nProduct backlog, in order:\n\n" + "\n\n".join(
        format_backlog_item(item) for item in backlog
    )


def propose_goal_message(
    backlog: list[BacklogItem], capacity: int, product_goal: str, previous: str | None, feedback: str
) -> str:
    message = backlog_message(backlog, capacity)
    if product_goal:
        message = "Product goal:\n" + product_goal + "\n\n" + message
    if previous is not None:
        message += "\n\nYour previous goal:\n" + previous
    if feedback:
        message += "\n\nFeedback on your previous goal:\n" + feedback
    return message


def propose_candidates_message(
    backlog: list[BacklogItem], goal: str, capacity: int, previous: list[str] | None, feedback: str
) -> str:
    message = "Approved sprint goal:\n" + goal + "\n\n" + backlog_message(backlog, capacity)
    if previous is not None:
        message += "\n\nYour previous choice:\n" + ", ".join(previous)
    if feedback:
        message += "\n\nFeedback on your previous choice:\n" + feedback
    return message


def publish_message(stories: list[UserStory]) -> str:
    """Each story with what to do in Jira, and the summary and description to publish."""
    parts = []
    for story in stories:
        action = f"update {story['tracker_key']}" if story["tracker_key"] else "new"
        summary = f"Como {story['as_a']}, quiero {story['i_want']}"
        parts.append(f"[{story['id']}] {action}\nSummary: {summary}\nDescription:\n{format_story(story)}")
    return "Publish these approved stories in Jira:\n\n" + "\n\n".join(parts)
