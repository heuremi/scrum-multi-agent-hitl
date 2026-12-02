"""What the terminal interfaces share."""

from agent_flow.domain.question import Answer, Question, answer_problem


def confirm(question):
    return input(question).strip().lower() in ("y", "yes")


def print_record(number, record):
    fields = dict(record)
    print(f"{number}. {fields.pop('kind')} · {fields.pop('at')}")
    for key, value in fields.items():
        if isinstance(value, dict):
            value = ", ".join(f"{name}={item}" for name, item in value.items())
        print(f"   {key}:", str(value).replace("\n", "\n     "))


def answer_question(question: Question, ask=input) -> Answer:
    """Show the question with its options, another answer and "I don't know", and ask until the choice fits it."""
    options = question["options"]
    other, unknown = len(options) + 1, len(options) + 2
    print(f"\n[{question['header']}] {question['question']}")
    for number, option in enumerate(options, start=1):
        print(f"  {number}. {option['label']}: {option['description']}")
    print(f"  {other}. Another answer\n  {unknown}. I don't know")
    how = "the numbers, separated by commas" if question["multi_select"] else "a number"
    while True:
        numbers = [int(part) for part in ask(f"Choose {how}: ").replace(",", " ").split() if part.isdigit()]
        if not numbers or not all(1 <= number <= unknown for number in numbers):
            print(f"Choose between 1 and {unknown}.")
            continue
        answer: Answer = {
            "selected": [options[number - 1]["label"] for number in numbers if number < other],
            "other": ask("Your answer: ") if other in numbers else "",
            "unknown": unknown in numbers,
        }
        problem = answer_problem(question, answer)
        if problem is None:
            return answer
        print(problem)
