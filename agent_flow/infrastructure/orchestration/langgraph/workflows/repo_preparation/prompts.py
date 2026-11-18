MAX_CHANGES_SHOWN = 20


def developer_says(output, success):
    if success:
        return "The developer says:\n" + output
    return "WARNING: the developer failed. This is the error:\n" + output


def help_question(detail, output, success):
    return "The repository is not ready yet: " + detail + "\n" + developer_says(output, success) + "\n\nReply with what the developer needs."


def review_question(detail, output, success):
    return detail + "\n" + developer_says(output, success) + '\n\nReply "yes" to continue with this branch, or describe the changes you want.'


def repo_url_question(workdir, url, error):
    if error:
        return clone_failed(url, error) + "\n\nReply with the repository URL to try again."
    return f"The working directory {workdir} is empty. Reply with the URL of the project's repository to clone it there."


def clone_failed(url, error):
    return f"Could not clone {url}:\n{error}"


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
