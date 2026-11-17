import argparse
import uuid
from pathlib import Path

from langgraph.checkpoint.memory import InMemorySaver
from langgraph.types import Command

from agent_flow.workflows.user_stories import build_user_stories_graph, initial_user_stories_state


def main():
    parser = argparse.ArgumentParser(description="Run the Product Owner flow (for testing).")
    parser.add_argument("--context", required=True, help="path to the context document")
    parser.add_argument("--instruction", required=True, help="what the student asks for")
    args = parser.parse_args()

    graph = build_user_stories_graph(checkpointer=InMemorySaver())
    config = {"configurable": {"thread_id": str(uuid.uuid4())}}
    context = Path(args.context).read_text(encoding="utf-8")

    result = graph.invoke(initial_user_stories_state(args.instruction, context), config)
    while "__interrupt__" in result:
        print(result["__interrupt__"][0].value)
        reply = input("\nYour reply: ")
        result = graph.invoke(Command(resume=reply), config)

    print("\nResult:")
    for story in result["stories"]:
        print(f"{story['id']}: {story['status']} (refinements: {story['refinements']})")


if __name__ == "__main__":
    main()