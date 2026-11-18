from langgraph.types import Command


def run_with_replies(graph, state, replies, thread_id="test-thread"):
    """Run a graph, answering each pause with the next reply. Return (final state, questions shown)."""
    config = {"configurable": {"thread_id": thread_id}}
    result = graph.invoke(state, config)
    questions = []
    for reply in replies:
        assert "__interrupt__" in result, f"the graph finished before the reply {reply!r}"
        questions.append(result["__interrupt__"][0].value)
        result = graph.invoke(Command(resume=reply), config)
    assert "__interrupt__" not in result, "the graph is still waiting for a reply"
    return result, questions
