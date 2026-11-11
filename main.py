from agent_flow.core.session.langgraph import LangGraphSessionService
from agent_flow.interfaces.cli import run


def main():
    # composition root: choose the SessionService implementation here
    run(LangGraphSessionService())


if __name__ == "__main__":
    main()
