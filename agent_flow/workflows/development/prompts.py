REVIEW_QUESTION = "Do you approve it, or what would you change?"


def plan_review_question(plan):
    return "Proposed plan:\n" + plan + "\n" + REVIEW_QUESTION


def code_review_question(output, success, workdir, files):
    if success:
        title = "OpenCode finished. This is its answer:"
    else:
        title = "WARNING: OpenCode failed. This is the error:"

    return title + "\n" + output + "\n\nFiles in " + workdir + ": " + ", ".join(files) + "\n" + REVIEW_QUESTION
