import argparse

from agent_flow.application.ports import StoryTrackerError
from agent_flow.application.use_cases.sprint_planning import SprintPlanning
from agent_flow.domain.backlog import NoKickoff
from agent_flow.domain.development import Status
from agent_flow.domain.planning import NotOwner, Planning, WrongStatus
from agent_flow.domain.question import InvalidReply
from agent_flow.domain.sprint import (
    EmptyBacklog,
    NoPlanning,
    NotPositive,
    PartlyPublished,
    PlanningInProgress,
    SprintAlreadyPlanned,
    SprintNotFinished,
)
from agent_flow.interfaces.cli.common import answer_question, confirm, print_record

RULE_ERRORS = (
    EmptyBacklog,
    NoKickoff,
    NoPlanning,
    NotPositive,
    PartlyPublished,
    PlanningInProgress,
    SprintAlreadyPlanned,
    SprintNotFinished,
    NotOwner,
    WrongStatus,
    StoryTrackerError,
    InvalidReply,
)
CURRENT_SPRINT = 0  # value of --metrics when it comes without a sprint number


def parse_args(argv=None):
    parser = argparse.ArgumentParser(prog="main.py planning", description="Plan the next sprint in the terminal.")
    parser.add_argument("--capacity", type=int, help="story points the team can complete in the sprint (to start)")
    parser.add_argument("--weeks", type=int, help="length of the sprint in weeks (to start)")
    group = parser.add_mutually_exclusive_group()
    group.add_argument(
        "--metrics",
        nargs="?",
        type=int,
        const=CURRENT_SPRINT,
        metavar="SPRINT",
        help="show the records of the last finished planning of a sprint (the current sprint if no number is given)",
    )
    group.add_argument("--abandon", action="store_true", help="close the open planning without finishing it")
    return parser.parse_args(argv)


def start_or_continue(sprint_planning: SprintPlanning, capacity, weeks) -> bool:
    try:
        planning = sprint_planning.current()
    except NoPlanning:
        planning = None

    if planning and planning.is_open() and planning.machine == sprint_planning.machine:
        print(f"Continuing the planning of sprint {planning.sprint_number}")
        if capacity is not None or weeks is not None:
            print(
                f"--capacity and --weeks are ignored: this planning started with {planning.capacity} points "
                f"and {planning.weeks} weeks. To start another one, run --abandon first."
            )
        return True
    if capacity is None or weeks is None:
        print("To start a planning, give --capacity and --weeks.")
        return False
    print("Starting the sprint planning. The agents are working...")
    sprint_planning.start(capacity, weeks)
    return True


def plan(sprint_planning: SprintPlanning, capacity, weeks):
    if not start_or_continue(sprint_planning, capacity, weeks):
        return

    planning = sprint_planning.current()
    while planning.is_open():
        if planning.status == Status.WAITING:
            print()
            print(planning.question)
            if planning.questions:
                sprint_planning.answer([answer_question(question, input) for question in planning.questions])
            else:
                sprint_planning.answer(input("Your reply: "))
        elif planning.status == Status.STOPPED and confirm("The step stopped before ending. Retry? [y/n] "):
            sprint_planning.retry()
        else:
            break
        planning = sprint_planning.current()

    print_status(sprint_planning, planning)


def print_status(sprint_planning: SprintPlanning, planning: Planning):
    if planning.status != Status.FINISHED:
        print(f"{planning} is {planning.status}.")
        return
    print()
    print("Outcome:", planning.outcome)
    print(planning.summary)
    if planning.is_completed():
        for story, tasks in sprint_planning.current_sprint().sprint_backlog.items():
            print(f"{story}: {', '.join(tasks)}")


def show_records(sprint_planning: SprintPlanning, sprint_number: int | None):
    planning = sprint_planning.finished_planning(sprint_number)
    records = sprint_planning.records(sprint_number)
    print("Sprint:", planning.sprint_number)
    print("Outcome:", planning.outcome)

    if not records:
        print("No records.")
    for number, record in enumerate(records, 1):
        print()
        print_record(number, record)


def abandon(sprint_planning: SprintPlanning):
    planning = sprint_planning.abandon()
    print(f"{planning} was abandoned.")


def run(sprint_planning: SprintPlanning, argv=None):
    args = parse_args(argv)
    try:
        if args.metrics is not None:
            show_records(sprint_planning, args.metrics or None)
        elif args.abandon:
            abandon(sprint_planning)
        else:
            plan(sprint_planning, args.capacity, args.weeks)
    except RULE_ERRORS as error:
        print(error)
