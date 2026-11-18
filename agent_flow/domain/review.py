EXACT_YES = ("yes", "si", "sí")

# Values returned by decide_after_attempt.
DONE = "done"
LIMIT_REACHED = "limit_reached"
RETRY = "retry"


def is_exact_yes(text: str) -> bool:
    return text.strip().lower() in EXACT_YES


def decide_after_attempt(succeeded: bool, attempts: int, max_attempts: int) -> str:
    if succeeded:
        return DONE
    if attempts >= max_attempts:
        return LIMIT_REACHED
    return RETRY
