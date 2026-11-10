import argparse

from agent_flow.core.session import FINISHED, NOT_FOUND, WAITING, SessionService


def parse_args(argv=None):
    parser = argparse.ArgumentParser(description="Run the multi-agent flow.")
    parser.add_argument("--thread", help="thread_id of a session to resume")
    return parser.parse_args(argv)


def print_summary(values):
    developer = values["developer"]
    print("Plan approved:", developer["plan_approved"])
    print("Code approved:", developer["code_approved"])


def run(service: SessionService, argv=None):
    args = parse_args(argv)

    if args.thread:
        status = service.status(args.thread)
        if status.state == NOT_FOUND:
            print("Session not found:", args.thread)
            return
        print("Session:", status.thread_id)
        if status.state == FINISHED:
            print("This session has already finished.")
            print_summary(status.values)
            return
    else:
        task = input("What should the agent build? ")
        status = service.start(task)
        print("Session:", status.thread_id)

    while status.state == WAITING:
        print(status.question)
        reply = input("Your reply: ")
        status = service.resume(status.thread_id, reply)

    print_summary(status.values)
