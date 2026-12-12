"""Lesson 1: Condition and Event, with timestamps so you can see who sleeps.

Run:  python3 00_cond_event.py           # both demos
      python3 00_cond_event.py forget    # the guests forget to call notify_all()
"""

import sys
import threading
import time

START = time.monotonic()
print_lock = threading.Lock()


def say(msg: str) -> None:
    # One lock around print, so lines from different threads never merge
    with print_lock:
        name = threading.current_thread().name
        print(f"{time.monotonic() - START:3.1f}s  {name:<8} {msg}")


# ---------------------------------------------------------------- Condition
def condition_demo(forget: bool) -> None:
    say("--- Condition: MainThread waits until 3 guests have arrived")
    cond = threading.Condition()  # a lock and a waiting room, in one object
    arrived: list[str] = []  # shared state: touch it only while holding cond

    def guest(delay: float) -> None:
        time.sleep(delay)
        with cond:  # take the lock
            arrived.append(threading.current_thread().name)
            say(f"arrived, {len(arrived)} so far")
            if not forget:
                cond.notify_all()  # wake the waiters; they re-check their test
        # lock released here

    guests = [
        threading.Thread(target=guest, args=(d,), name=n)
        for n, d in [("ann", 0.5), ("bob", 1.0), ("cy", 1.5)]
    ]
    for g in guests:
        g.start()

    with cond:
        say("waiting (holding no lock while asleep)")
        # Sleeps, wakes on each notify_all(), re-checks the test, sleeps again.
        # The timeout is only so the 'forget' mode ends.
        ok = cond.wait_for(lambda: len(arrived) >= 3, timeout=3)
        say(f"wait_for returned {ok}, arrived = {arrived}")
    for g in guests:
        g.join()


# -------------------------------------------------------------------- Event
def event_demo() -> None:
    say("--- Event: MainThread waits until another thread says 'stop'")
    stop = threading.Event()  # a flag, starts False

    say(f"is_set() = {stop.is_set()}, calling wait(timeout=0.5)")
    say(f"wait returned {stop.wait(timeout=0.5)}: timed out, flag still False")

    def stopper() -> None:
        time.sleep(1)
        say("calling set()")
        stop.set()
        say("set() returned, I keep running")

    t = threading.Thread(target=stopper, name="stopper")
    t.start()
    say("calling wait()")
    say(f"wait returned {stop.wait()}")
    say(f"wait again returned {stop.wait()} at once: the flag stays set")
    t.join()


if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] == "forget":
        condition_demo(forget=True)
    else:
        condition_demo(forget=False)
        print()
        START = time.monotonic()
        event_demo()
