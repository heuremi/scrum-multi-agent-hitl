from agent_flow.domain.development import DevelopmentEvent, EventKind
from agent_flow.infrastructure.repository.memory.development_history import MemoryDevelopmentHistory

READ = DevelopmentEvent(EventKind.TOOL, "read: a.py")
TEXT = DevelopmentEvent(EventKind.TEXT, "Done.")
QUESTION = DevelopmentEvent(EventKind.QUESTION, "", "Is the plan OK?")


def test_the_events_of_a_development_are_kept_in_order():
    history = MemoryDevelopmentHistory()
    history.follow("dev-1")
    history.add_agent_event(READ)
    history.add("dev-1", QUESTION)
    history.add_agent_event(TEXT)

    assert history.events("dev-1") == [READ, QUESTION, TEXT]
    assert history.events("dev-1", start=1) == [QUESTION, TEXT]


def test_following_another_development_keeps_the_history_of_the_previous_one():
    history = MemoryDevelopmentHistory()
    history.follow("dev-1")
    history.add_agent_event(READ)

    history.follow("dev-2")
    history.add_agent_event(TEXT)

    assert history.events("dev-1") == [READ]
    assert history.events("dev-2") == [TEXT]


def test_agent_events_before_following_a_development_are_dropped():
    history = MemoryDevelopmentHistory()
    history.add_agent_event(READ)
    history.follow("dev-1")

    assert history.events("dev-1") == []


def test_a_development_without_events_has_an_empty_history():
    assert MemoryDevelopmentHistory().events("dev-1") == []
