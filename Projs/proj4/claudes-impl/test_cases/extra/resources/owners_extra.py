# More cases for choose_owners() in coordinator.py, in the style of the
# provided owners_check.py. Run from the project directory:
#
#   python3 test_cases/extra/resources/owners_extra.py
#
# After each case it also checks that choose_owners() left its arguments
# unchanged: the coordinator builds 'holders' from the very lists stored in its
# WorkerInfo objects, so changing them would corrupt what it knows. Sorting a
# list in place is allowed; adding or removing shards is not.

import os
import sys

# Run from the project directory: import its modules, not this directory's
sys.path.insert(0, os.getcwd())

import coordinator  # noqa: E402

# Each case is a tuple (description, holders, live_ids)
CASES = [
    (
        "Holdings listed out of order, workers listed out of order",
        {2: [3, 1], 1: [2, 0]},
        {1, 2},
    ),
    (
        "A live worker that holds no shards at all",
        {1: [0, 1], 2: [], 3: [1, 2]},
        {1, 2, 3},
    ),
    (
        "Shard IDs with gaps: shards nobody holds are not unavailable",
        {1: [7, 3], 2: [5]},
        {1, 2},
    ),
    (
        "The down worker held the only copies of shards 2 and 4",
        {1: [0, 2, 4], 2: [0, 1], 3: [1, 3]},
        {2, 3},
    ),
    (
        "Six workers, every shard held by three",
        {
            1: [0, 1, 2, 3],
            2: [2, 3, 4, 5],
            3: [4, 5, 6, 7],
            4: [0, 1, 6, 7],
            5: [0, 2, 4, 6],
            6: [1, 3, 5, 7],
        },
        {1, 2, 3, 4, 5, 6},
    ),
    (
        "Six workers, every shard held by three, three of them down",
        {
            1: [0, 1, 2, 3],
            2: [2, 3, 4, 5],
            3: [4, 5, 6, 7],
            4: [0, 1, 6, 7],
            5: [0, 2, 4, 6],
            6: [1, 3, 5, 7],
        },
        {2, 4, 6},
    ),
    (
        "A tie goes to the lower ID, even when it is listed last",
        {9: [0], 3: [0]},
        {3, 9},
    ),
    (
        "A single worker",
        {4: [0, 1, 2]},
        {4},
    ),
    (
        "A single worker, down",
        {4: [0, 1, 2]},
        set(),
    ),
]


def normalized(holders: dict[int, list[int]]) -> dict[int, list[int]]:
    return {worker_id: sorted(shards) for worker_id, shards in holders.items()}


if __name__ == "__main__":
    for description, holders, live_ids in CASES:
        print(description)
        print(f"  Holders: {holders}")
        print(f"  Live workers: {sorted(live_ids)}")
        holders_before, live_before = normalized(holders), set(live_ids)
        result = coordinator.choose_owners(holders, live_ids)
        if not isinstance(result, tuple) or len(result) != 2:
            print(f"  choose_owners() returned {result!r}, expected a tuple of 2 items")
            continue
        assignment, unavailable = result
        print(f"  Assignment: {assignment}")
        print(f"  Unavailable shards: {unavailable}")
        unchanged = normalized(holders) == holders_before and live_ids == live_before
        print(f"  Arguments unchanged: {'yes' if unchanged else 'NO'}")
