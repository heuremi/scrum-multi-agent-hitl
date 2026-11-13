def plan_message(task, previous_plan="", feedback=""):
    message = "Your task is the Jira issue " + task + ". Make an implementation plan for it. Do not implement anything, only the plan."
    message = message + "\n\nBefore planning, follow the Jira and GitHub steps in your instructions: read the issue, look for related issues and use them as requirements."

    if feedback != "":
        message = message + "\n\nThis was your previous plan:\n" + previous_plan + "\n\nThe human asked for these changes:\n" + feedback

    return message


def code_message(task, plan, previous_output="", feedback=""):
    message = "Implement the Jira issue " + task + "\n\nFollow this approved plan:\n" + plan

    if feedback != "":
        message = message + "\n\nYou already implemented a version (the files are in the folder). This was your previous answer:\n" + previous_output + "\n\nThe human asked for these changes:\n" + feedback

    return message
