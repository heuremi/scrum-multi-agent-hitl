import argparse

from agent_flow.core.session import FINISHED, NOT_FOUND, STOPPED, WAITING, InvalidIssueKeyError, SessionService


def start_session(service: SessionService):
    while True:
        issue_key = input("Jira issue key: ")
        try:
            return service.start(issue_key)
        except InvalidIssueKeyError as error:
            print(error)


def parse_args(argv=None):
    parser = argparse.ArgumentParser(description="Run the multi-agent flow.")
    parser.add_argument("--thread", help="thread_id of a session to resume")
    return parser.parse_args(argv)


def print_summary(status):
    print("Outcome:", status.outcome)
    print(status.summary)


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
            print_summary(status)
            return
    else:
        status = start_session(service)
        print("Session:", status.thread_id)

    while status.state in (WAITING, STOPPED):
        if status.state == STOPPED:
            print("The session stopped while an agent was working. Repeating that step...")
            reply = None
        else:
            print(status.question)
            reply = input("Your reply: ")
        status = service.resume(status.thread_id, reply)

    print_summary(status)
