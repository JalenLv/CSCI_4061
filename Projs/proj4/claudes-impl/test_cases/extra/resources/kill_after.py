# Run a worker, pass its output through, and SIGKILL it DELAY seconds after it
# prints a line starting with TRIGGER: a real crash at a known point, unlike
# faults.py's --down, which keeps the process running.
#
#   python3 kill_after.py TRIGGER DELAY command...
#
# Run the worker as 'python3 -u' so its lines arrive as they're printed.

import ctypes
import signal
import subprocess
import sys
import threading

PR_SET_PDEATHSIG = 1


def die_with_parent() -> None:
    ctypes.CDLL(None).prctl(PR_SET_PDEATHSIG, signal.SIGKILL)


trigger, delay, command = sys.argv[1], float(sys.argv[2]), sys.argv[3:]
child = subprocess.Popen(
    command,
    stdout=subprocess.PIPE,
    stderr=subprocess.STDOUT,
    text=True,
    preexec_fn=die_with_parent,
)
timer = None
assert child.stdout is not None
for line in child.stdout:
    sys.stdout.write(line)
    sys.stdout.flush()
    if timer is None and line.startswith(trigger):
        timer = threading.Timer(delay, child.kill)
        timer.start()
child.wait()
if child.returncode == -signal.SIGKILL:
    print("Worker process killed")
else:
    print(f"Worker exited with status {child.returncode} before it was killed")
