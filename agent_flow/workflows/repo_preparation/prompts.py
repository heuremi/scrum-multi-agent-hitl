MAX_CHANGES_SHOWN = 20


def help_question(detail, output):
    return "The repository is not ready yet: " + detail + "\nThe developer says:\n" + output + "\n\nReply with what the developer needs (for example, the repository URL)."


def review_question(detail, output):
    return detail + "\nThe developer says:\n" + output + '\n\nReply "yes" to continue with this branch, or describe the changes you want.'


def changes_question(changes):
    return (
        "The working directory has uncommitted changes:\n"
        + shorten(changes)
        + "\n\nThe developer will not discard, stash or commit them, and they would be included in the commit of this task."
        + '\nReply "continue" to keep them and go on, or fix them yourself first and then reply "done".'
    )


def changes_feedback(changes, reply):
    return "Before you started, I was asked what to do with these uncommitted changes in the working directory:\n" + shorten(changes) + "\nMy answer: " + reply


def shorten(changes):
    lines = changes.splitlines()
    if len(lines) <= MAX_CHANGES_SHOWN:
        return changes
    return "\n".join(lines[:MAX_CHANGES_SHOWN]) + f"\n... and {len(lines) - MAX_CHANGES_SHOWN} more"
