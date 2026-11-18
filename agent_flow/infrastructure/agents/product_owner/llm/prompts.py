from pathlib import Path

from agent_flow.domain.story import format_story, numbered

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
# NOT_TO_ASK is shared: analyze, generate and refine must agree on what is not worth asking.
NOT_TO_ASK = load_prompt("not_to_ask").strip()
STORY_RULES = load_prompt("story_rules").replace("{{NOT_TO_ASK}}", NOT_TO_ASK)

ANALYZE_SYSTEM = load_prompt("analyze").replace("{{NOT_TO_ASK}}", NOT_TO_ASK)
GENERATE_SYSTEM = load_prompt("generate").replace("{{STORY_RULES}}", STORY_RULES)
REFINE_SYSTEM = load_prompt("refine").replace("{{STORY_RULES}}", STORY_RULES)
ADD_STORY_SYSTEM = load_prompt("add_story").replace("{{STORY_RULES}}", STORY_RULES)


def task_prompt(instruction, context):
    return f"Instruction from the student:\n{instruction}\n\nContext:\n{context}"


def refine_user_prompt(instruction, context, story, approved_stories, new_answers, new_feedback):
    approved = "\n\n".join(format_story(s) for s in approved_stories) or "(none yet)"
    previous = story["feedback_history"][:-1] if new_feedback else story["feedback_history"]
    return (
        task_prompt(instruction, context)
        + "\n\nApproved stories (read only):\n" + approved
        + "\n\nStory to refine:\n" + format_story(story)
        + "\n\nNew answers to its open questions:\n" + (numbered(new_answers) or "(none)")
        + "\n\nNew feedback:\n" + (new_feedback or "(none)")
        + "\n\nPrevious feedback (already applied):\n" + (numbered(previous) or "(none)")
    )


def add_story_user_prompt(instruction, context, approved_stories, request):
    approved = "\n\n".join(format_story(s) for s in approved_stories) or "(none yet)"
    return (
        task_prompt(instruction, context)
        + "\n\nApproved stories (read only):\n" + approved
        + "\n\nMissing story requested by the human:\n" + request
    )
