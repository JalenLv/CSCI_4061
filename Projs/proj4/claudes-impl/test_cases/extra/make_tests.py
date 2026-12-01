# Writes tests_extra.json and output/ for the extra tests from the scenarios
# below. Run from the project directory, after 'make':
#
#   python3 test_cases/extra/make_tests.py           # write the extra suite
#   python3 test_cases/extra/make_tests.py --check   # check simulate() first
#
# Expected output comes from simulate(): a sequential model of the spec with no
# gRPC and no threads, which calls fl_model in the order the coordinator does,
# so its accuracies and losses are the real ones. --check runs it on the
# provided tests' scenarios and compares the result with their expected files.
#
# Test n uses ports PORT_BASE + 10n (coordinator) to PORT_BASE + 10n + 9
# (workers), so a process left over from one test can't answer for another.

import dataclasses
import json
import math
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.chdir(ROOT)
sys.path.insert(0, ROOT)

import faults  # noqa: E402
import fl_data  # noqa: E402
import fl_model  # noqa: E402

EXTRA = "test_cases/extra"
RESOURCES = f"{EXTRA}/resources"
# kill_after.py kills a worker this long after its trigger line
KILL_DELAY_SEC = 1


@dataclasses.dataclass
class Worker:
    worker_id: int
    shards: list[int]
    down: list[tuple[int, int | None]] = dataclasses.field(default_factory=list)
    slow: list[int] = dataclasses.field(default_factory=list)
    # False: output goes to /dev/null and isn't compared
    check: bool = True
    # Seconds to wait before starting the worker
    delay: float = 0
    # Killed by kill_after.py KILL_DELAY_SEC after it starts training this round
    killed_in: int | None = None


@dataclasses.dataclass
class Scenario:
    slug: str
    name: str
    description: str
    workers: list[Worker]
    rounds: int
    coordinator_delay: float = 0
    # Start the coordinator first, then the workers
    coordinator_first: bool = False
    # Options for measure.py, which then wraps the coordinator
    measure: list[str] = dataclasses.field(default_factory=list)


# Copies of 'workers' with some fields changed: {worker_id: {field: value}}
def changed(workers: list[Worker], changes: dict[int, dict]) -> list[Worker]:
    result = [dataclasses.replace(w) for w in workers]
    for w in result:
        for field, value in changes.get(w.worker_id, {}).items():
            setattr(w, field, value)
    return result


# The provided tests' usual four workers
FOUR = [
    Worker(1, [0, 1, 2, 3]),
    Worker(2, [2, 3, 4, 5]),
    Worker(3, [4, 5, 6, 7]),
    Worker(4, [0, 1, 6, 7]),
]


def four_workers(changes: dict[int, dict] | None = None) -> list[Worker]:
    return changed(FOUR, changes or {})


def choose(holders: dict[int, list[int]], live: set[int]):
    """The spec's assignment rule, written independently of coordinator.py."""
    counts = {w: 0 for w in sorted(holders) if w in live}
    assignment: dict[int, list[int]] = {w: [] for w in counts}
    unavailable = []
    for shard in sorted({s for shards in holders.values() for s in shards}):
        candidates = sorted((counts[w], w) for w in counts if shard in holders[w])
        if not candidates:
            unavailable.append(shard)
            continue
        owner = candidates[0][1]
        assignment[owner].append(shard)
        counts[owner] += 1
    return assignment, unavailable


def is_down(worker: Worker, round_num: int) -> bool:
    return any(
        round_num >= first and (end is None or round_num < end)
        for first, end in worker.down
    )


def simulate(sc: Scenario) -> tuple[list[str], dict[int, list[str]]]:
    workers = sorted(sc.workers, key=lambda w: w.worker_id)
    for w in workers:
        for r in w.slow:
            # A slow round holds the worker's lock about 3 s. The next round's
            # request waits ~1 s and still makes its deadline, but a second slow
            # round in a row pushes the third request past its own: timing-bound
            assert r + 1 not in w.slow, f"worker {w.worker_id}: slow twice in a row"
            # Slow in the last round, its late lines race with shutdown
            assert r < sc.rounds or not w.check, f"worker {w.worker_id}: slow at end"
        if w.killed_in is not None:
            # Its reply goes out at once and the kill comes 1 s later, so another
            # worker must be slow that round to keep the coordinator waiting
            assert any(w.killed_in in o.slow for o in workers if o is not w)

    out = {w.worker_id: [f"Worker {w.worker_id} started"] for w in workers}
    coord = [f"Coordinator started, waiting for {len(workers)} workers"]
    for w in workers:
        coord.append(f"Worker {w.worker_id} registered with shards {sorted(w.shards)}")
    live = {w.worker_id: True for w in workers}

    def dead(w: Worker, r: int) -> bool:
        return w.killed_in is not None and r > w.killed_in

    weights = fl_model.init_weights()
    test_set = fl_data.load_test_set()
    for r in range(1, sc.rounds + 1):
        for w in workers:
            if live[w.worker_id] or dead(w, r):
                continue
            if is_down(w, r):
                out[w.worker_id].append(
                    f"FAULT: Worker is down in round {r}, rejecting Ping request"
                )
            else:
                out[w.worker_id].append(f"Round {r}: Ping received")
                live[w.worker_id] = True
                coord.append(f"Round {r}: Worker {w.worker_id} is back up")

        holders = {w.worker_id: sorted(w.shards) for w in workers}
        assignment, unavailable = choose(holders, {i for i in live if live[i]})
        coord.append(f"Round {r}: Assignment {assignment}")
        if unavailable:
            coord.append(f"Round {r}: Shards {unavailable} are unavailable")

        updates = {}
        for w in workers:
            shards = assignment.get(w.worker_id)
            if not shards:
                continue
            lines = out[w.worker_id]
            if dead(w, r) or is_down(w, r):
                if not dead(w, r):
                    lines.append(
                        f"FAULT: Worker is down in round {r}, rejecting Train request"
                    )
                live[w.worker_id] = False
                coord.append(f"Round {r}: Worker {w.worker_id} is down")
                continue
            samples = fl_data.load_shards(shards)
            lines.append(
                f"Round {r}: Training on shards {shards} ({len(samples)} samples)"
            )
            if r in w.slow:
                delay = faults.SLOW_DELAY_SEC
                lines.append(f"FAULT: Training is slow, will take {delay} seconds")
                lines.append(f"Round {r}: Deadline passed, discarding update")
                coord.append(f"Round {r}: Worker {w.worker_id} timed out")
                continue
            updates[w.worker_id] = (fl_model.train(weights, samples), len(samples))

        quorum = math.ceil(len(workers) / 2)
        if len(updates) < quorum:
            coord.append(
                f"Round {r}: Skipped, received {len(updates)} of the {quorum} "
                "updates required"
            )
            continue
        weights = fl_model.federated_average(updates)
        accuracy, loss = fl_model.evaluate(weights, test_set)
        coord.append(
            f"Round {r}: {len(updates)} updates, accuracy {accuracy:.4f}, "
            f"loss {loss:.3f}"
        )

    coord.append("Coordinator shutting down")
    for w in workers:
        if w.killed_in is not None:
            out[w.worker_id].append("Worker process killed")
        else:
            out[w.worker_id].append(f"Worker {w.worker_id} shutting down")
    return coord, out


def measure_lines(options: list[str]) -> list[str]:
    values = dict(zip(options[::2], options[1::2]))
    lines = []
    if "--wall" in values:
        lines.append(f"Finished within {float(values['--wall']):g} s")
    if "--cpu" in values:
        lines.append(f"Used less than {float(values['--cpu']):g} s of CPU time")
    return lines


def port(n: int, k: int) -> str:
    return f"$((PORT_BASE+{10 * n + k}))"


def sequence_test(n: int, sc: Scenario) -> dict:
    coord_lines, worker_lines = simulate(sc)
    tests, worker_names = [], []
    for k, w in enumerate(sc.workers, start=1):
        name = f"Worker {w.worker_id}"
        worker_names.append(name)
        args = f"{w.worker_id} {port(n, k)} {port(n, 0)} --shards "
        args += ",".join(map(str, w.shards))
        ranges = [f"{first}-{'' if end is None else end}" for first, end in w.down]
        for text in ranges:
            args += f" --down {text}"
        for r in w.slow:
            args += f" --slow-at {r}"
        flags = []
        if ranges:
            flags.append("down " + ", ".join(ranges))
        if w.slow:
            flags.append("slow at " + ", ".join(map(str, w.slow)))
        if w.killed_in is not None:
            inner = (
                f'python3 {RESOURCES}/kill_after.py "Round {w.killed_in}: Training" '
                f"{KILL_DELAY_SEC} python3 -u worker.py {args}"
            )
            flags.append(f"killed {KILL_DELAY_SEC} s into round {w.killed_in}")
        else:
            inner = f"python3 worker.py {args}"
        if w.delay:
            inner = f"sleep {w.delay:g}; exec {inner}"
            flags.append(f"starts after {w.delay:g} s")
        else:
            inner = f"exec {inner}"
        if w.check:
            output_file = f"{EXTRA}/output/{sc.slug}_worker_{w.worker_id}.txt"
            write(output_file, worker_lines[w.worker_id])
        else:
            inner += " > /dev/null 2>&1"
            output_file = f"{EXTRA}/output/empty.txt"
            flags.append("output not checked")
        desc = f"Worker {w.worker_id}, holding shards {','.join(map(str, w.shards))}"
        if flags:
            desc += f" ({'; '.join(flags)})"
        tests.append(
            {
                "name": name,
                "description": desc,
                "command": f"bash -c '{inner}'",
                "output_file": output_file,
            }
        )

    inner = f"python3 coordinator.py {port(n, 0)} {len(sc.workers)} {sc.rounds}"
    desc = f"Coordinator, {len(sc.workers)} workers, {sc.rounds} rounds"
    if sc.measure:
        inner = f"python3 {RESOURCES}/measure.py {' '.join(sc.measure)} {inner}"
        coord_lines = coord_lines + measure_lines(sc.measure)
        desc += f", run by measure.py {' '.join(sc.measure)}"
    if sc.coordinator_delay:
        inner = f"sleep {sc.coordinator_delay:g}; exec {inner}"
        desc += f", starts after {sc.coordinator_delay:g} s"
    else:
        inner = f"exec {inner}"
    output_file = f"{EXTRA}/output/{sc.slug}_coordinator.txt"
    write(output_file, coord_lines)
    tests.append(
        {
            "name": "Coordinator",
            "description": desc,
            "command": f"bash -c '{inner}'",
            "output_file": output_file,
        }
    )

    def step(kind: str, names: list[str]) -> list[dict]:
        return [{"target": name, "type": kind} for name in names]

    if sc.coordinator_first:
        steps = [
            step("start", ["Coordinator"]),
            step("start", worker_names),
            step("finish", ["Coordinator"]),
            step("finish", worker_names),
        ]
    else:
        steps = [
            step("start", worker_names),
            step("run", ["Coordinator"]),
            step("finish", worker_names),
        ]
    return {
        "name": sc.name,
        "type": "sequence",
        "description": sc.description,
        "points": 1,
        "tests": tests,
        "steps": steps,
    }


def write(path: str, lines: list[str]) -> None:
    with open(path, "w") as f:
        f.write("".join(line + "\n" for line in lines))


def owners_test() -> dict:
    sys.path.insert(0, RESOURCES)
    import owners_extra

    lines = []
    for description, holders, live_ids in owners_extra.CASES:
        assignment, unavailable = choose(holders, live_ids)
        lines += [
            description,
            f"  Holders: {holders}",
            f"  Live workers: {sorted(live_ids)}",
            f"  Assignment: {assignment}",
            f"  Unavailable shards: {unavailable}",
            "  Arguments unchanged: yes",
        ]
    output_file = f"{EXTRA}/output/owners_extra.txt"
    write(output_file, lines)
    return {
        "name": "Shard Assignment Edge Cases",
        "description": "Calls choose_owners() directly, as owners_check.py does, on "
        "cases the provided ones skip: holdings out of order, a live worker holding "
        "nothing, gaps in the shard IDs (a shard nobody holds is not unavailable), "
        "six workers with three copies of every shard, ties won by a lower ID listed "
        "last, a single worker live and down. Each assignment list must be in "
        "ascending order and the arguments must come back unchanged.",
        "points": 1,
        "command": f"bash -c 'exec python3 {RESOURCES}/owners_extra.py'",
        "output_file": output_file,
    }


def lock_test(n: int) -> dict:
    slug = "train_lock"
    write(
        f"{EXTRA}/output/{slug}_worker_1.txt",
        [
            "Worker 1 started",
            "Round 1: Training on shards [0, 1] (200 samples)",
            f"FAULT: Training is slow, will take {faults.SLOW_DELAY_SEC} seconds",
            "Round 2: Training on shards [0] (100 samples)",
            "Worker 1 shutting down",
        ],
    )
    write(
        f"{EXTRA}/output/{slug}_driver.txt",
        [
            "Round 1 reply: 200 samples, 650 weights",
            "Round 2 reply: 100 samples, 650 weights",
            "Replies finished in this order: round 1, round 2",
            "Shutdown succeeded",
        ],
    )
    return {
        "name": "Worker Trains One Request at a Time",
        "type": "sequence",
        "description": "lock_driver.py stands in for the coordinator. It sends Train "
        "for round 1, which is slow (3 s), and 0.5 s later Train for round 2, both "
        "with a 10 s deadline. Round 2 must wait for the lock and finish second. "
        "Without the lock it trains at once and finishes first, and the worker's own "
        "output reads the same, so the driver's order line is the check.",
        "points": 1,
        "tests": [
            {
                "name": "Worker 1",
                "description": "Worker 1, holding shards 0,1 (slow at 1)",
                "command": f"bash -c 'exec python3 worker.py 1 {port(n, 1)} "
                f"{port(n, 0)} --shards 0,1 --slow-at 1'",
                "output_file": f"{EXTRA}/output/{slug}_worker_1.txt",
            },
            {
                "name": "Lock Driver",
                "description": "Sends two overlapping Train requests, reports the "
                "order they finished in, then sends Shutdown",
                "command": f"bash -c 'exec python3 {RESOURCES}/lock_driver.py "
                f"{port(n, 0)} {port(n, 1)}'",
                "output_file": f"{EXTRA}/output/{slug}_driver.txt",
            },
        ],
        "steps": [
            [{"target": "Worker 1", "type": "start"}],
            [{"target": "Lock Driver", "type": "run"}],
            [{"target": "Worker 1", "type": "finish"}],
        ],
    }


FIVE = [
    Worker(1, [0, 1, 2]),
    Worker(2, [2, 3, 4]),
    Worker(3, [4, 5, 6]),
    Worker(4, [6, 7, 0]),
    Worker(5, [1, 3, 5, 7]),
]
THREE = [
    Worker(1, [0, 1, 2, 3, 4, 5]),
    Worker(2, [0, 1, 2, 6, 7]),
    Worker(3, [3, 4, 5, 6, 7]),
]
SIX = [
    Worker(1, [0, 1, 2, 3]),
    Worker(2, [2, 3, 4, 5]),
    Worker(3, [4, 5, 6, 7]),
    Worker(4, [0, 1, 6, 7]),
    Worker(5, [0, 2, 4, 6]),
    Worker(6, [1, 3, 5, 7]),
]


# (scenario or a marker for a hand-made test), in suite order
EXTRA_TESTS: list = [
    Scenario(
        "coordinator_late",
        "Coordinator Starts After Its Workers",
        "Three workers start 3 s before the coordinator, so each Register call must "
        "wait for it (wait_for_ready=True) rather than fail with UNAVAILABLE. gRPC's "
        "reconnect backoff means they register a few seconds after it starts.",
        THREE,
        rounds=2,
        coordinator_delay=3,
    ),
    Scenario(
        "coordinator_waits",
        "Coordinator Waits for Late Workers Without Busy Waiting",
        "The coordinator starts first and its workers 3 s later. measure.py checks "
        "the coordinator's total CPU time: a loop that keeps checking the number of "
        "registered workers burns the whole 3 s, where waiting on a condition "
        "variable costs almost nothing.",
        [Worker(1, [0, 1, 2, 3], delay=3), Worker(2, [4, 5, 6, 7], delay=3)],
        rounds=2,
        coordinator_first=True,
        measure=["--cpu", "1.5"],
    ),
    Scenario(
        "reverse_registration",
        "Workers Register in Reverse Order, IDs Not Starting From 1",
        "Workers 9, 6 and 4 start 0.5 s apart in that order, worker 9 with its "
        "shards listed out of order. The coordinator must still list them, and "
        "build each assignment, in ascending order of worker ID.",
        [
            Worker(9, [7, 0, 4, 6, 5]),
            Worker(6, [2, 3, 4, 5], delay=0.5),
            Worker(4, [0, 1, 2, 3], delay=1),
        ],
        rounds=3,
    ),
    Scenario(
        "one_worker",
        "A Single Worker Holding Every Shard",
        "One worker trains on all 800 samples. The quorum for one worker is 1.",
        [Worker(1, list(range(8)))],
        rounds=2,
    ),
    Scenario(
        "five_workers",
        "Five Workers With Uneven Holdings",
        "Five workers holding three or four shards each; every round assigns "
        "{1: [0], 2: [2, 3], 3: [4, 5], 4: [6, 7], 5: [1]}.",
        FIVE,
        rounds=4,
    ),
    Scenario(
        "idle_worker",
        "A Worker Assigned No Shards Gets No Train Request",
        "Worker 2's only shard goes to worker 1, so it is assigned [] and must get "
        "no Train request (one would also report 0 samples, which "
        "federated_average() rejects). Shards 4-7 are held by no one, which does not "
        "make them unavailable.",
        [Worker(1, [0, 1, 2, 3]), Worker(2, [0]), Worker(3, [1])],
        rounds=3,
    ),
    "owners",
    Scenario(
        "concurrent_train",
        "Train Requests Run Concurrently",
        "All four workers are slow in round 1. Requests started together time out "
        "together after 2 s; one at a time they take 8 s. measure.py checks the "
        "coordinator's elapsed time (about 3.3 s when correct). The coordinator "
        "starts first so registration adds no reconnect delay. Round 1 is skipped "
        "(0 of 2 updates) and round 2 succeeds after each worker's lock frees up.",
        four_workers({i: {"slow": [1]} for i in range(1, 5)}),
        rounds=2,
        coordinator_first=True,
        measure=["--wall", "6"],
    ),
    Scenario(
        "slow_first_round",
        "Slow Worker in Round 1",
        "Worker 2 is slow in the very first round. It times out, stays live, and "
        "trains normally in round 2 once its round 1 training ends.",
        four_workers({2: {"slow": [1]}}),
        rounds=3,
    ),
    Scenario(
        "slow_last_round",
        "Slow Worker in the Final Round",
        "Worker 4 is slow in the last round. The coordinator times it out, finishes "
        "the round, and shuts every worker down, including worker 4 while it is "
        "still training. All processes must exit. Worker 4's output is not checked: "
        "its late lines race with its shutdown.",
        four_workers({4: {"slow": [3], "check": False}}),
        rounds=3,
    ),
    Scenario(
        "quorum_five",
        "Quorum of Three With Five Workers",
        "Five workers make the quorum 3. In round 2 workers 4 and 5 time out and the "
        "round completes with 3 updates; in round 4 workers 1-3 time out and the "
        "round is skipped with 2.",
        changed(
            FIVE,
            {
                1: {"slow": [4]},
                2: {"slow": [4]},
                3: {"slow": [4]},
                4: {"slow": [2]},
                5: {"slow": [2]},
            },
        ),
        rounds=5,
    ),
    Scenario(
        "down_from_start",
        "Unreachable From Round 1 On",
        "Worker 3 is unreachable from the first round and never returns. Its round 1 "
        "shards are missed, its shards go to worker 1 from round 2, its Pings fail "
        "silently, and it still gets a Shutdown request and exits.",
        changed(THREE, {3: {"down": [(1, None)]}}),
        rounds=4,
    ),
    Scenario(
        "all_down",
        "Every Worker Unreachable",
        "Both workers are unreachable in rounds 2 and 3. Round 2 gets no updates; "
        "round 3 starts with no live workers, so the assignment is {}, shards 0-5 are "
        "unavailable, and no Train request goes out. Both answer their Pings in "
        "round 4. Shards 6 and 7 are held by no one.",
        [
            Worker(1, [0, 1, 2, 3], down=[(2, 4)]),
            Worker(2, [2, 3, 4, 5], down=[(2, 4)]),
        ],
        rounds=5,
    ),
    Scenario(
        "down_twice",
        "Down Twice, Back Twice",
        "Worker 3 is unreachable in round 2 and in rounds 4-5 (--down given twice). "
        "It answers the Ping in round 3 and is assigned shards in that same round, "
        "fails again in round 4, and is back in round 6.",
        four_workers({3: {"down": [(2, 3), (4, 6)]}}),
        rounds=7,
    ),
    Scenario(
        "id_order",
        "Failure Messages in Worker ID Order",
        "In round 2 worker 1 is slow while workers 2 and 4 are unreachable. Their "
        "UNAVAILABLE errors arrive at once and worker 1's timeout 2 s later, but the "
        "messages must still read 1, 2, 4. With one update the round is skipped. "
        "Worker 2 answers its Ping in round 3, worker 4 in round 4.",
        four_workers({1: {"slow": [2]}, 2: {"down": [(2, 3)]}, 4: {"down": [(2, 4)]}}),
        rounds=5,
    ),
    "lock",
    Scenario(
        "crash",
        "A Worker Process That Really Crashes",
        "Worker 2 is killed with SIGKILL 1 s into round 2, after its reply but while "
        "the coordinator still waits for slow worker 1. Unlike --down, nothing "
        "answers on its port: its round 3 request and later Pings fail with "
        "UNAVAILABLE, and the coordinator's Shutdown request to it fails too, which "
        "it must ignore.",
        four_workers({1: {"slow": [2]}, 2: {"killed_in": 2}}),
        rounds=5,
    ),
    Scenario(
        "six_workers",
        "Six Workers, Overlapping Failures",
        "Six workers with three copies of every shard (quorum 3). Worker 2 is "
        "unreachable in rounds 2-4, worker 5 from round 3 on, worker 6 is slow in "
        "round 4 and worker 1 in round 6.",
        changed(
            SIX,
            {
                1: {"slow": [6]},
                2: {"down": [(2, 5)]},
                5: {"down": [(3, None)]},
                6: {"slow": [4]},
            },
        ),
        rounds=7,
    ),
]

# The provided tests' scenarios: (slug in test_cases/output, scenario)
PROVIDED = [
    ("coordinator_register", four_workers(), 0),
    ("one_round", [Worker(1, list(range(8))), Worker(2, list(range(8)))], 1),
    ("two_workers", [Worker(1, list(range(8))), Worker(2, list(range(8)))], 5),
    ("four_workers", four_workers(), 8),
    ("slow_coordinator", four_workers({3: {"slow": [3], "check": False}}), 5),
    ("down_last_round", four_workers({2: {"down": [(5, None)]}}), 5),
    (
        "quorum",
        four_workers(
            {i: {"slow": [3], "check": False} for i in (1, 2, 4)}
        ),
        5,
    ),
    ("failover", four_workers({2: {"down": [(3, None)], "check": False}}), 6),
    (
        "unavailable",
        four_workers(
            {
                1: {"down": [(2, None)], "check": False},
                2: {"down": [(3, None)], "check": False},
            }
        ),
        6,
    ),
    ("slow_worker", four_workers({3: {"slow": [2]}}), 5),
    ("rejoin", four_workers({2: {"down": [(3, 6)]}}), 8),
    (
        "combined",
        four_workers(
            {
                1: {"down": [(2, 6)]},
                2: {"down": [(4, 7)]},
                3: {"slow": [5]},
                4: {"slow": [8]},
            }
        ),
        10,
    ),
]


def check_provided() -> bool:
    ok = True
    for slug, workers, rounds in PROVIDED:
        coord, out = simulate(Scenario(slug, slug, "", workers, rounds))
        files = {"coordinator": coord}
        for w in workers:
            if w.check:
                files[f"worker_{w.worker_id}"] = out[w.worker_id]
        for suffix, lines in files.items():
            with open(f"test_cases/output/{slug}_{suffix}.txt") as f:
                expected = f.read()
            same = expected == "".join(line + "\n" for line in lines)
            ok = ok and same
            print(f"{'same' if same else 'DIFFERENT'}: {slug}_{suffix}.txt")
    import owners_check

    parts = [("part1", owners_check.PART1_CASES), ("part2", owners_check.PART2_CASES)]
    for part, cases in parts:
        lines = []
        for description, holders, live_ids in cases:
            assignment, unavailable = choose(holders, live_ids)
            lines += [
                description,
                f"  Holders: {holders}",
                f"  Live workers: {sorted(live_ids)}",
                f"  Assignment: {assignment}",
                f"  Unavailable shards: {unavailable}",
            ]
        path = f"test_cases/output/owners_{part}_shard_assignment.txt"
        with open(path) as f:
            same = f.read() == "".join(line + "\n" for line in lines)
        ok = ok and same
        print(f"{'same' if same else 'DIFFERENT'}: {os.path.basename(path)}")
    return ok


if __name__ == "__main__":
    if sys.argv[1:] == ["--check"]:
        sys.exit(0 if check_provided() else 1)

    for name in os.listdir(f"{EXTRA}/output"):
        os.remove(f"{EXTRA}/output/{name}")
    write(f"{EXTRA}/output/empty.txt", [])
    tests = []
    for n, item in enumerate(EXTRA_TESTS, start=1):
        if item == "owners":
            tests.append(owners_test())
        elif item == "lock":
            tests.append(lock_test(n))
        else:
            tests.append(sequence_test(n, item))
    suite = {"name": "Project 4 Extra Tests", "timeout": 20, "tests": tests}
    with open(f"{EXTRA}/tests_extra.json", "w") as f:
        json.dump(suite, f, indent=2)
        f.write("\n")
    print(f"Wrote {len(tests)} tests to {EXTRA}/tests_extra.json")
