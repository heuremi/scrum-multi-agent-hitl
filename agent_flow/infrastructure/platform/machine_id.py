import uuid
from pathlib import Path

MACHINE_ID_FILE = Path.home() / ".agent_flow" / "machine_id"


def machine_id(path: Path = MACHINE_ID_FILE) -> str:
    """Id of this machine: created the first time and kept in a local file."""
    if path.exists() and (saved := path.read_text(encoding="utf-8").strip()):
        return saved
    path.parent.mkdir(parents=True, exist_ok=True)
    new_id = str(uuid.uuid4())
    path.write_text(new_id, encoding="utf-8")
    return new_id
