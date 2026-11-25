"""What the terminal interfaces share."""


def confirm(question):
    return input(question).strip().lower() in ("y", "yes")


def print_record(number, record):
    fields = dict(record)
    print(f"{number}. {fields.pop('kind')} · {fields.pop('at')}")
    for key, value in fields.items():
        if isinstance(value, dict):
            value = ", ".join(f"{name}={item}" for name, item in value.items())
        print(f"   {key}:", str(value).replace("\n", "\n     "))
