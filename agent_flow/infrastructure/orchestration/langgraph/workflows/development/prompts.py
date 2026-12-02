DEVELOPER_ASKS = "The Developer needs your answers to go on."
REVIEW_QUESTION = 'Reply "yes" to approve, or describe the changes you want.'


def plan_review_question(plan):
    return "Proposed plan:\n" + plan + "\n\n" + REVIEW_QUESTION


def code_review_question(output, success):
    if success:
        title = "The developer finished implementing. Its summary:"
    else:
        title = "WARNING: the developer failed. This is the error:"

    return title + "\n" + output + "\n\n" + REVIEW_QUESTION
