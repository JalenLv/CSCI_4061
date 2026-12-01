# Run a command, pass its output through, then report whether it stayed within
# time limits. Lets an extra test check what the output alone can't show.
#
#   python3 measure.py [--wall SEC] [--cpu SEC] command...
#
# --wall  Elapsed time from start to exit
# --cpu   User plus system CPU time of the command (from wait4's rusage)
#
# The command gets SIGKILL if this wrapper dies first (testius kills only the
# process it started), so it can't linger on its port.

import argparse
import ctypes
import os
import signal
import subprocess
import sys
import time

PR_SET_PDEATHSIG = 1


def die_with_parent() -> None:
    ctypes.CDLL(None).prctl(PR_SET_PDEATHSIG, signal.SIGKILL)


parser = argparse.ArgumentParser()
parser.add_argument("--wall", type=float)
parser.add_argument("--cpu", type=float)
parser.add_argument("command", nargs=argparse.REMAINDER)
args = parser.parse_args()

start = time.monotonic()
child = subprocess.Popen(args.command, preexec_fn=die_with_parent)
_, status, usage = os.wait4(child.pid, 0)
wall = time.monotonic() - start
cpu = usage.ru_utime + usage.ru_stime

if args.wall is not None:
    if wall <= args.wall:
        print(f"Finished within {args.wall:g} s")
    else:
        print(f"Took {wall:.1f} s, limit {args.wall:g} s")
if args.cpu is not None:
    if cpu <= args.cpu:
        print(f"Used less than {args.cpu:g} s of CPU time")
    else:
        print(f"Used {cpu:.2f} s of CPU time, limit {args.cpu:g} s")
sys.exit(os.waitstatus_to_exitcode(status))
