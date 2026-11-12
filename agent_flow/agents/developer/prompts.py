def jira_context(jira_site):
    if jira_site == "":
        return ""

    return (
        "\n\nYou have read-only access to Jira (site " + jira_site + ") through the jira_* tools. "
        "Before planning, check whether there are Jira issues related to the task. "
        "If you find one, use its requirements and acceptance criteria. If not, plan with the task text."
    )


def plan_message(task, previous_plan="", feedback="", jira_site=""):
    message = "Make an implementation plan for: " + task + ". Do not implement anything, only the plan."
    message = message + jira_context(jira_site)

    if feedback != "":
        message = message + "\n\nThis was your previous plan:\n" + previous_plan + "\n\nThe human asked for these changes:\n" + feedback

    return message


def code_message(task, plan, previous_output="", feedback=""):
    message = "Implement this task: " + task + "\n\nFollow this approved plan:\n" + plan

    if feedback != "":
        message = message + "\n\nYou already implemented a version (the files are in the folder). This was your previous answer:\n" + previous_output + "\n\nThe human asked for these changes:\n" + feedback

    return message
