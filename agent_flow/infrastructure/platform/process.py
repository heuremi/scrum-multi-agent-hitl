import atexit
import os
import signal
import subprocess
import weakref

started = weakref.WeakSet()


def start_process(command, **options):
    """Start the command; on Linux and macOS in its own process group, so kill_process_tree reaches what it starts."""
    if os.name != "nt":
        options["start_new_session"] = True
    process = subprocess.Popen(command, **options)
    started.add(process)
    return process


@atexit.register
def kill_the_ones_still_running():
    """In its own group a process no longer gets the terminal's Ctrl+C, so ending the program stops it."""
    for process in list(started):
        if process.poll() is None:
            kill_process_tree(process)


def kill_process_tree(process):
    if os.name == "nt":
        subprocess.run(["taskkill", "/F", "/T", "/PID", str(process.pid)], capture_output=True)
        return
    try:
        os.killpg(process.pid, signal.SIGKILL)
    except (ProcessLookupError, PermissionError):  # no group left, or not started by start_process
        process.kill()
