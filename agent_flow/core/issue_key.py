import re

# A Jira issue key: project key, a hyphen and the issue number.
ISSUE_KEY_PATTERN = re.compile(r"[A-Z][A-Z0-9]+-[0-9]+")


class InvalidIssueKeyError(ValueError):
    """The text is not a Jira issue key. Its own type lets interfaces tell it apart from other errors."""


def normalize_issue_key(text):
    """Return the key without spaces and in uppercase. Raise InvalidIssueKeyError if it is not a Jira issue key."""
    key = text.strip().upper()
    if not ISSUE_KEY_PATTERN.fullmatch(key):
        raise InvalidIssueKeyError(f"{text!r} is not a Jira issue key")
    return key
