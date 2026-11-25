from agent_flow.domain.sprint_plan import format_backlog_item

SCOPE_REMINDER = "If the reply adds to or contradicts the Jira issue's acceptance criteria, do not apply that part and say why, as your instructions say."

# The formats use placeholders, not example values: weak models copy example values as their answer.
TASKS_FORMAT = (
    '```json\n{"tasks": [{"summary": <text>, "description": <text>, "acceptance_criteria": [<text>, ...], "hours": <number>}]}\n```\n'
    "Write one object per task, with your own texts and hours in place of the <...> placeholders."
)


def selection_format(keys):
    points = ", ".join(f'"{key}": <points>' for key in keys)
    return (
        '```json\n{"story_points": {' + points + '}, "selected": [<keys of the selected stories>]}\n```\n'
        "Write your story points in place of each <points>, and the keys you select, in quotes, in place of"
        " <keys of the selected stories>."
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
        return "The human reviewed your implementation and asked for these changes:\n" + feedback + "\n\n" + SCOPE_REMINDER + " Apply the rest, then end with your summary."

    return "The human approved the plan. Implement the task as agreed in your latest plan."


def commit_message():
    return "The human approved your implementation. Commit your changes now, as your instructions say. Do not change any file."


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
            "End with the full JSON block:\n" + TASKS_FORMAT
        )

    return (
        "Break this story of the sprint into tasks, as your instructions say:\n\n"
        + format_backlog_item({**story, "story_points": story_points})
        + "\n\nEnd with this JSON block:\n" + TASKS_FORMAT
    )