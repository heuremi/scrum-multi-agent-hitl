from agent_flow.domain.agent_run import AgentEvent
from agent_flow.infrastructure.agent_event_log.memory import LIMIT_REACHED, MemoryAgentEventLog

READ = AgentEvent("tool", "read: a.py")
TEXT = AgentEvent("text", "Done.")


def test_the_events_of_the_followed_development_are_kept_in_order():
    log = MemoryAgentEventLog()
    log.follow("dev-1")
    log.add(READ)
    log.add(TEXT)

    assert log.events("dev-1") == [READ, TEXT]
    assert log.events("dev-1", start=1) == [TEXT]


def test_following_the_same_development_again_keeps_its_events():
    log = MemoryAgentEventLog()
    log.follow("dev-1")
    log.add(READ)

    log.follow("dev-1")

    assert log.events("dev-1") == [READ]


def test_following_another_development_starts_empty_and_forgets_the_previous_one():
    log = MemoryAgentEventLog()
    log.follow("dev-1")
    log.add(READ)

    log.follow("dev-2")
    log.add(TEXT)

    assert log.events("dev-2") == [TEXT]
    assert log.events("dev-1") == []


def test_events_before_following_a_development_are_dropped():
    log = MemoryAgentEventLog()
    log.add(READ)
    log.follow("dev-1")

    assert log.events("dev-1") == []


def test_after_the_limit_one_event_says_that_the_next_ones_are_not_kept():
    log = MemoryAgentEventLog(max_events=2)
    log.follow("dev-1")
    for _ in range(5):
        log.add(READ)

    assert log.events("dev-1") == [READ, READ, LIMIT_REACHED]
