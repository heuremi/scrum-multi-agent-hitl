from agent_flow.domain.pull_request import PullRequestVerdict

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


def pull_request_review_question(pull_request, verdict, check):
    """The pause after a delivery; verdict and check are the ones of the last check of the pull request, if any."""
    if verdict == PullRequestVerdict.UNKNOWN:
        return (
            f"Could not read the pull request {pull_request} in GitHub, so it is not known whether it was reviewed"
            f" or merged:\n{check}\n\nReply to check it again."
        )
    if verdict == PullRequestVerdict.PENDING:
        return (
            f"The pull request {pull_request} is not ready yet: {check}\n\n"
            "Reply when it has been reviewed, and it will be checked again."
        )
    if verdict == PullRequestVerdict.CHANGES_REQUESTED:
        return (
            f"The changes were pushed to the same pull request: {pull_request}\n\n"
            "Reply when it has been reviewed again, and it will be checked."
        )
    return (
        f"The pull request is open: {pull_request}\n\n"
        "Another member of the team has to review it in GitHub and, if they approve it, merge it."
        " Reply when it has been reviewed, and it will be checked."
    )


SUMMARIES = {
    PullRequestVerdict.APPROVED: "The pull request was approved and merged: {}. The task is done.",
    PullRequestVerdict.MERGED_WITHOUT_APPROVAL: (
        "The pull request was merged without an approval: {}. The task is done, but no other member of the team approved it."
    ),
    PullRequestVerdict.CLOSED: "The pull request was closed without merging: {}. The task can be developed again.",
}


NOT_DONE_NOTE = "WARNING: the task is not done in Jira yet: move it to done by hand."


def tracker_unreadable_note(error):
    return (
        f"WARNING: could not check the task in Jira ({error or type(error).__name__}):"
        " check that it is done and move it by hand if it is not."
    )


def pull_request_summary(verdict, pull_request, note=""):
    return SUMMARIES[verdict].format(pull_request) + ("\n\n" + note if note else "")
