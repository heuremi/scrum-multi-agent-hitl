import subprocess
import sys
import threading
from pathlib import Path

from agent_flow.infrastructure.platform.process import kill_process_tree, start_process

ROOT = Path(__file__).resolve().parents[2]

# Its child shares its output, so that output ends only when both are gone.
STARTS_A_CHILD = (
    "import subprocess, sys, time\n"
    "subprocess.Popen([sys.executable, '-c', 'import time; time.sleep(30)'], stdout=sys.stdout, stderr=sys.stderr)\n"
    "print('started', flush=True)\n"
    "time.sleep(30)\n"
)

ENDS_WHILE_A_PROCESS_RUNS = (
    "import subprocess, sys\n"
    "from agent_flow.infrastructure.platform.process import start_process\n"
    f"process = start_process([sys.executable, '-c', {STARTS_A_CHILD!r}], stdout=subprocess.PIPE, stderr=sys.stderr, text=True)\n"
    "process.stdout.readline()\n"
)


def ended_within(stream, seconds):
    reader = threading.Thread(target=stream.read, daemon=True)
    reader.start()
    reader.join(timeout=seconds)
    return not reader.is_alive()


def test_killing_a_process_also_stops_what_it_started():
    process = start_process([sys.executable, "-c", STARTS_A_CHILD], stdout=subprocess.PIPE, text=True)
    assert process.stdout.readline() == "started\n"

    kill_process_tree(process)
    process.wait()

    assert ended_within(process.stdout, 10)


def test_ending_the_program_stops_the_processes_still_running():
    program = subprocess.Popen([sys.executable, "-c", ENDS_WHILE_A_PROCESS_RUNS], cwd=ROOT, stderr=subprocess.PIPE, text=True)

    assert ended_within(program.stderr, 10)
