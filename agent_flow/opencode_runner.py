import shutil
import subprocess

from agent_flow.config import OPENCODE_MODEL, WORKDIR


def run_opencode(agent, message, timeout):
    # se mandan los mensajes hasta el salto de línea así que lo quité
    message = message.replace("\n", " ")

    opencode = shutil.which("opencode")
    process = subprocess.run(
        [opencode, "run", "--agent", agent, "--model", OPENCODE_MODEL, "--dir", WORKDIR, message],
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=timeout,
    )

    if process.returncode == 0:
        return True, process.stdout
    return False, process.stderr
