from agent_flow.domain.question import UNKNOWN, format_asked
from agent_flow.domain.sprint_plan import MAX_TASK_HOURS, format_backlog_item, format_points, task_description

SCOPE_REMINDER = "If the reply adds to or contradicts the Jira issue's acceptance criteria, do not apply that part and say why, as your instructions say."

# The formats use placeholders, not example values: weak models copy example values as their answer.
TASKS_FORMAT = (
    '```json\n{"tasks": [{"summary": <text>, "description": <text>, "acceptance_criteria": [<text>, ...], "hours": <number>}]}\n```\n'
    "Write one object per task, with your own texts and hours in place of the <...> placeholders."
)
# The limit comes from the domain, which also checks it, so the instructions do not repeat the number.
TASK_HOURS_RULE = f"Each task takes at most {MAX_TASK_HOURS} hours: split bigger ones."


def selection_format(keys):
    points = ", ".join(f'"{key}": <points>' for key in keys)
    return (
        '```json\n{"story_points": {' + points + '}, "selected": [<keys of the selected stories>]}\n```\n'
        "Write your story points in place of each <points>, and the keys you select, in quotes, in place of"
        " <keys of the selected stories>."
    )


def publication_format(story_keys):
    stories = ", ".join(f'"{key}": [<keys of its tasks>]' for key in story_keys)
    return (
        '```json\n{"sprint_id": <id of the sprint>, "stories": {' + stories + "}}\n```\n"
        "Write the id Jira gave the sprint in place of <id of the sprint>, and the keys Jira gave the tasks of each story,"
        " in quotes, in place of <keys of its tasks>."
    )


def prepare_repo_message(task, feedback="", first_turn=True):
    if not first_turn:
        return "The human replied:\n" + feedback + "\n\nContinue preparing the repository for the Jira issue " + task + ", as your instructions say. Do not plan or implement anything."

    message = "Your task is the Jira issue " + task + ". Prepare the repository for it, as your instructions say. Do not plan or implement anything."
    if feedback != "":
        message += "\n\n" + feedback
    return message


def plan_message(task, feedback=""):
    if feedback != "":
        return "The human reviewed your plan and replied:\n" + feedback + '\n\nStart with "## Answers": say what you will apply and what you will not. ' + SCOPE_REMINDER + ' Then write "## Plan" with the full updated plan. Do not implement anything.'

    message = "Your task is the Jira issue " + task + ". Make an implementation plan for it. Do not implement anything, only the plan."
    return message + "\n\nBefore planning, follow the Jira and GitHub steps in your instructions: read the issue, look for related issues and use them as requirements."


def code_message(feedback=""):
    if feedback != "":
        return "The human reviewed your implementation and asked for these changes:\n" + feedback + "\n\n" + SCOPE_REMINDER + " Apply the rest, then end with your summary and the Definition of Done checklist, as your instructions say."

    return "The human approved the plan. Implement the task as agreed in your latest plan."


# How each step goes on after the human's answers; the sprint planning steps end with the JSON block they must give.
GO_ON = {
    "plan": SCOPE_REMINDER + " Then go on with your plan, as your instructions say. Do not implement anything.",
    "code": SCOPE_REMINDER + " Then go on implementing, as your instructions say.",
    "estimate": "Then give the story points and the selection, as your instructions say. End with the full JSON block:\n",
    "break_down": "Then break the story into tasks, as your instructions say. " + TASK_HOURS_RULE + " End with the full JSON block:\n",
}


def answers_message(step, answers, answer_format=""):
    return (
        "The human answered your questions:\n\n" + format_asked(answers) + "\n\n"
        f'Where the answer is "{UNKNOWN}", the human does not know: decide yourself, state your assumption in your answer'
        " and do not ask that question again. " + GO_ON[step] + answer_format
    )


def commit_message(base_branch):
    base = f"`{base_branch}`" if base_branch else "the repository's default branch"
    return (
        "The human approved your implementation. Deliver it now, as your instructions say: commit, push the branch"
        f" and open a pull request into {base}. Do not change any file."
    )


def move_to_done_message(task):
    return (
        f"Your pull request for the Jira issue {task} was merged. Move the issue to done, as your instructions say."
        " Do not change any file."
    )


def list_requested_changes_message(task, pull_request):
    return (
        f"Reviewers requested changes in your pull request {pull_request} for the Jira issue {task}."
        " List them, as your instructions say. Do not change any file."
    )


def estimate_message(goal, candidates, capacity, feedback=""):
    answer_format = selection_format([item["key"] for item in candidates])
    if feedback != "":
        return (
            feedback + "\n\nGive the story points and the selection again, as your instructions say. "
            "End with the full JSON block:\n" + answer_format
        )

    stories = "\n\n".join(format_backlog_item(item) for item in candidates)
    return (
        "We are planning a sprint, as your instructions say.\n"
        f"Sprint goal: {goal}\nCapacity: {capacity} story points.\n\n"
        "Candidate stories, in backlog order:\n\n" + stories + "\n\n"
        "Give story points to every candidate and select the stories for this sprint. End with this JSON block:\n"
        + answer_format
    )


def break_down_message(story, story_points, feedback=""):
    if feedback != "":
        return (
            feedback + f"\n\nBreak the story {story['key']} into tasks again, as your instructions say. "
            + TASK_HOURS_RULE + " End with the full JSON block:\n" + TASKS_FORMAT
        )

    return (
        "Break this story of the sprint into tasks, as your instructions say. " + TASK_HOURS_RULE + "\n\n"
        + format_backlog_item({**story, "story_points": story_points})
        + "\n\nEnd with this JSON block:\n" + TASKS_FORMAT
    )


def publish_message(plan, sprint_name, sprint_start, sprint_end, jira_site, project_key, feedback=""):
    answer_format = publication_format([story["key"] for story in plan["stories"]])
    if feedback != "":
        return (
            feedback + "\n\nCheck in Jira what you already published, so you create nothing twice, and finish publishing"
            " the sprint, as your instructions say. When every step is done, end with the full JSON block:\n" + answer_format
        )

    stories = "\n\n".join(format_planned_story(story) for story in plan["stories"])
    return (
        "The human approved the sprint plan. Publish it in Jira, as your instructions say.\n"
        "If a previous attempt was cut, part of this plan may already be in Jira: check what exists and create only what is missing.\n"
        f"Jira site: {jira_site}\nProject: {project_key}\n"
        f"Sprint: {sprint_name}, from {sprint_start.isoformat()} to {sprint_end.isoformat()}.\n"
        f"Sprint goal: {plan['goal']}\n\n"
        "Stories of the sprint, with their story points and tasks:\n\n" + stories + "\n\n"
        "When every step is done, end with this JSON block:\n" + answer_format
    )


def format_planned_story(story):
    lines = [f"[{story['key']}] Story points: {format_points(story['story_points'])}"]
    for number, task in enumerate(story["tasks"], start=1):
        lines += [
            "",
            f"Task {number}: {task['summary']} ({format_points(task['hours'])} hours)",
            task_description(task),
        ]
    return "\n".join(lines)