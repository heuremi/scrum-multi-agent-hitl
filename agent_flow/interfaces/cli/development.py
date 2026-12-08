import argparse

from agent_flow.application.use_cases.task_development import TaskDevelopment
from agent_flow.domain.development import Development, MachineBusy, NotOwner, Status, WrongStatus
from agent_flow.domain.question import InvalidReply
from agent_flow.domain.sprint import NoSprintPlanned, NotInSprint
from agent_flow.domain.task import (
    InvalidIssueKeyError,
    NoDevelopment,
    TaskAlreadyDone,
    TaskInProgress,
    normalize_issue_key,
)
from agent_flow.interfaces.cli.common import answer_question, confirm, print_record

RULE_ERRORS = (
    InvalidIssueKeyError,
    NoSprintPlanned,
    NotInSprint,
    TaskAlreadyDone,
    TaskInProgress,
    NoDevelopment,
    MachineBusy,
    NotOwner,
    WrongStatus,
    InvalidReply,
)


def parse_args(argv=None):
    parser = argparse.ArgumentParser(prog="main.py cli", description="Develop a task in the terminal.")
    group = parser.add_mutually_exclusive_group()
    group.add_argument("key", nargs="?", help="issue key of the task to start or continue (asked if missing)")
    group.add_argument("--metrics", metavar="KEY", help="show the records of the last finished development")
    group.add_argument("--abandon", metavar="KEY", help="close the open development without finishing it")
    return parser.parse_args(argv)


def ask_key():
    while True:
        try:
            return normalize_issue_key(input("Jira issue key: "))
        except InvalidIssueKeyError as error:
            print(error)


def start_or_continue(task_development: TaskDevelopment, key):
    try:
        development = task_development.current(key)
    except NoDevelopment:
        development = None

    if development and development.is_open() and development.machine == task_development.machine:
        print("Continuing the development of", key)
        return
    print("Starting the development of", key)
    task_development.start(key)


def develop(task_development: TaskDevelopment, key):
    key = normalize_issue_key(key)
    start_or_continue(task_development, key)

    development = task_development.current(key)
    while development.is_open():
        if development.status == Status.WAITING:
            print(development.question)
            if development.questions:
                task_development.answer(key, [answer_question(question, input) for question in development.questions])
            else:
                task_development.answer(key, input("Your reply: "))
        elif development.status == Status.STOPPED and confirm("The step stopped before ending. Retry? [y/n] "):
            task_development.retry(key)
        else:
            break
        development = task_development.current(key)

    print_status(development)


def print_status(development: Development):
    if development.status == Status.FINISHED:
        print("Outcome:", development.outcome)
        print(development.summary)
    else:
        print(f"The development of {development.task_key} is {development.status}.")


def show_records(task_development: TaskDevelopment, key):
    records = task_development.records(key)
    development = task_development.current(key)
    print("Task:", development.task_key)
    print("Outcome:", development.outcome)

    if not records:
        print("No records.")
    for number, record in enumerate(records, 1):
        print()
        print_record(number, record)


def abandon(task_development: TaskDevelopment, key):
    development = task_development.abandon(key)
    print(f"The development of {development.task_key} was abandoned.")


def run(task_development: TaskDevelopment, argv=None):
    args = parse_args(argv)
    try:
        if args.metrics:
            show_records(task_development, args.metrics)
        elif args.abandon:
            abandon(task_development, args.abandon)
        else:
            develop(task_development, args.key or ask_key())
    except RULE_ERRORS as error:
        print(error)
