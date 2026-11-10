REVIEW_QUESTION = "Do you approve it, or what would you change?"


def plan_message(task, previous_plan="", feedback=""):
    message = "Make an implementation plan for: " + task + ". Do not implement anything, only the plan."

    if feedback != "":
        message = message + "\n\nThis was your previous plan:\n" + previous_plan + "\n\nThe human asked for these changes:\n" + feedback

    return message


def code_message(task, plan, previous_output="", feedback=""):
    message = "Implement this task: " + task + "\n\nFollow this approved plan:\n" + plan

    if feedback != "":
        message = message + "\n\nYou already implemented a version (the files are in the folder). This was your previous answer:\n" + previous_output + "\n\nThe human asked for these changes:\n" + feedback

    return message


def plan_review_question(plan):
    return "Proposed plan:\n" + plan + "\n" + REVIEW_QUESTION


def code_review_question(output, success, workdir, files):
    if success:
        title = "OpenCode finished. This is its answer:"
    else:
        title = "WARNING: OpenCode failed. This is the error:"

    return title + "\n" + output + "\n\nFiles in " + workdir + ": " + ", ".join(files) + "\n" + REVIEW_QUESTION
