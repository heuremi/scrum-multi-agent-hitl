import pytest

from agent_flow.domain.review import DONE, LIMIT_REACHED, RETRY, decide_after_attempt, is_exact_yes


@pytest.mark.parametrize("text", ["yes", " Sí ", "SI"])
def test_exact_yes(text):
    assert is_exact_yes(text)


@pytest.mark.parametrize("text", ["yes please", "no", ""])
def test_not_exact_yes(text):
    assert not is_exact_yes(text)


def test_done_when_the_attempt_succeeded_even_at_the_limit():
    assert decide_after_attempt(True, 10, 10) == DONE


def test_limit_reached_when_attempts_run_out():
    assert decide_after_attempt(False, 3, 3) == LIMIT_REACHED


def test_retry_while_attempts_remain():
    assert decide_after_attempt(False, 2, 3) == RETRY
