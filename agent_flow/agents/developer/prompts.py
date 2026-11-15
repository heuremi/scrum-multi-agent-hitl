SCOPE_REMINDER = "If the reply adds to or contradicts the Jira issue's acceptance criteria, do not apply that part and say why, as your instructions say."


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