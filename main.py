from langgraph.types import Command

from agent_flow.graph import build_graph


def initial_state(task):
    return {
        "task": task,
        "plan": "",
        "plan_success": False,
        "plan_feedback": "",
        "plan_iterations": 0,
        "plan_approved": False,
        "coder_output": "",
        "code_success": False,
        "code_feedback": "",
        "code_iterations": 0,
        "code_approved": False,
    }


def main():
    task = input("What should the agent build? ")
    graph = build_graph()
    config = {"configurable": {"thread_id": "session-1"}}

    result = graph.invoke(initial_state(task), config)

    while "__interrupt__" in result:
        print(result["__interrupt__"][0].value)
        reply = input("Your reply: ")
        result = graph.invoke(Command(resume=reply), config)

    print("Plan approved:", result["plan_approved"])
    print("Code approved:", result["code_approved"])


if __name__ == "__main__":
    main()
