"""Serialize make commands per checkout, including setup and cleanup.

Invoked by Makefile. The inner make inherits the lock until its last task exits.
"""

import fcntl
import os
import sys


def run():
    with open("Makefile", "rb") as lock:
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            sys.exit("Another Cora task is running in this checkout.")
        os.set_inheritable(lock.fileno(), True)
        make = sys.argv[1]
        os.execvp(make, [make, "-f", "scripts/tasks.mk", *os.environ.pop("CORA_GOALS").split()])


if __name__ == "__main__":
    run()
