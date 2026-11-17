from pathlib import Path

SYSTEM_PROMPTS = Path(__file__).parent / "system_prompts"


def load_prompt(name):
    return (SYSTEM_PROMPTS / f"{name}.md").read_text(encoding="utf-8")


# Sources of the quality rubric in system_prompts/story_rules.md:
# - The choice of INVEST + ISO/IEC/IEEE 29148:2011 comes from musr (https://github.com/hkhoa-ng/musr),
#   whose prompts name both. The definitions are ours.
# - INVEST: Wake, B. (2003). "INVEST in Good Stories, and SMART Tasks". xp123.com
# - ISO/IEC/IEEE 29148:2011, clause 5.2.5 "Characteristics of individual requirements".
#   The standard describes requirements; here it is applied to acceptance criteria (our adaptation).
#   Definitions are paraphrased from memory and not yet checked against the standard's text.
STORY_RULES = load_prompt("story_rules")

ANALYZE_SYSTEM = load_prompt("analyze")
GENERATE_SYSTEM = load_prompt("generate").replace("{{STORY_RULES}}", STORY_RULES)
REFINE_SYSTEM = load_prompt("refine").replace("{{STORY_RULES}}", STORY_RULES)


def task_prompt(instruction, context):
    return f"Instruction from the student:\n{instruction}\n\nContext:\n{context}"


def numbered(items):
    return "\n".join(f"{number}. {item}" for number, item in enumerate(items, start=1))


def questions_message(questions):
    return (
        "Before writing the user stories I need to clarify:\n"
        + numbered(questions)
        + "\n\nAnswer each question by its number. If you do not know an answer, say so."
    )


def answers_section(questions, answers):
    return "\n\n## Questions answered by the human\n" + numbered(questions) + "\n\nAnswers:\n" + answers


def format_story(story):
    lines = [
        f"[{story['id']}]",
        f"As a: {story['as_a']}",
        f"I want: {story['i_want']}",
        f"So that: {story['so_that']}",
        "",
        "Acceptance criteria:",
        numbered(story["acceptance_criteria"]),
        "",
        "Source: " + story["source"],
    ]
    if story["open_questions"]:
        lines += ["", "Open questions:", numbered(story["open_questions"])]
    return "\n".join(lines)


REVIEW_OPTIONS = 'Reply "aprobar" to approve it, "rechazar" to reject it, or write your feedback to refine it.'


def review_message(story, number, total):
    return f"Story {number} of {total}\n\n" + format_story(story) + "\n\n" + REVIEW_OPTIONS


def refine_user_prompt(instruction, context, story, approved_stories):
    approved = "\n\n".join(format_story(s) for s in approved_stories) or "(none yet)"
    return (
        task_prompt(instruction, context)
        + "\n\nApproved stories (read only):\n" + approved
        + "\n\nStory to refine:\n" + format_story(story)
        + "\n\nFeedback history (the last one is the newest):\n" + numbered(story["feedback_history"])
    )