# Project 4: Claude's reference implementation

A complete implementation of CSCI 4061 Project 4 (federated learning over
gRPC), written alongside (never copied into) the owner's own work in
`Projs/proj4/code/`. Only the two files the spec marks `EDIT` carry solution
code: `coordinator.py` and `worker_impl.py`. Everything else is the unmodified
starter, plus three agent-owned additions: extra-test targets in the
`Makefile`, the `test_cases/extra/` suite, and a `.gitignore`.

## Status

| Suite | Result |
| --- | --- |
| Provided tests (`make test`) | 17/17 |
| Extra tests (`make test-extra`) | 18/18 |
| `owners_check.py part1`, `part2` | identical to the expected files |

Both suites passed in the course container on 12-01, as root, from a clean
build: about 25 s for the provided tests and 50 s for the extra tests.

Both suites were also run against 17 copies, each with one classic mistake
(table at the end), twice each; the unmodified control passed every run.
8 of the 17 pass all 17 provided tests. The extra suite catches 6 of those 8;
the other two (registering before the server starts, checking the deadline
after releasing the lock) change nothing a test can observe.

## Running it

From the repo root, in the course container:

```sh
IMG=$(docker images --format '{{.Repository}}:{{.Tag}}' | grep '^vsc-csci_4061' | head -1)
docker run --rm -i --ulimit nofile=1024:1024 \
  -v "$PWD":/work -w /work/Projs/proj4/claudes-impl "$IMG" \
  bash -lc 'make && make test-all; make clean clean-tests'
```

Inside a shell (`-it`, ending with plain `bash`):

```sh
make                       # generate federated_pb2*.py from federated.proto
make test                  # 17 provided tests, ports 2000-2006
make test-extra            # 18 extra tests, ports 2110-2289
make test-all              # both
make test-extra testnum=8  # one extra test, verbose
```

`port_base=N` moves both suites (provided at `N`, extra at `N + 100`). Run
`make clean clean-tests` inside the container before host-side work: build
and test output is root-owned on the host.

## Running the extra tests against the owner's code

The extra suite is written to the spec, so it stands in for the hidden tests
("different numbers of workers, different arrangements of data, and different
failures"). The owner's `code/` gets no new files, so use a scratch copy:

```sh
S=/tmp/proj4-check && rm -rf "$S" && cp -r Projs/proj4/code "$S"
cp -r Projs/proj4/claudes-impl/test_cases/extra "$S/test_cases/"
docker run --rm -it --ulimit nofile=1024:1024 -v "$S":/work -w /work "$IMG" bash
# inside:
make && PORT_BASE=2100 testius test_cases/extra/tests_extra.json
# add -v -n 8 for one test; before leaving, so the host's rm -rf works next time:
make clean clean-tests
```

`PORT_BASE` must be set: extra test `n` uses ports `PORT_BASE + 10n` (the
coordinator) to `PORT_BASE + 10n + 9` (its workers).

## How it works

**Worker** (`worker_impl.py`):

- `run_worker()` builds the server with the given interceptors, starts it,
  prints `Worker <id> started`, and only then registers: the coordinator may
  contact a worker as soon as it knows about it. `Register` uses
  `wait_for_ready=True`, so a worker started before its coordinator waits
  instead of failing with `UNAVAILABLE`.
- It then blocks on a `threading.Event`. `Shutdown()` only sets the event and
  returns; `run_worker()` stops the server with `server.stop(grace=1).wait()`
  and prints `Worker <id> shutting down`.
- `Train()` checks the requested shards first and aborts with
  `INVALID_ARGUMENT` if any isn't held, before touching the lock. Then, holding
  a `threading.Lock`, it loads the shards, prints `Training on shards`, trains,
  and checks `context.is_active()`. If the deadline has passed it prints
  `Deadline passed, discarding update` and returns an empty `TrainReply`.

**Coordinator** (`coordinator.py`):

- `Register()` creates a channel and stub (gRPC connects lazily, on the first
  call) and stores a `WorkerInfo` under a `threading.Condition`, then
  `notify_all()`. `wait_for_workers()` calls `wait_for(lambda: len(...) >=
  num_workers)`, which sleeps with the lock released and rechecks after each
  wakeup, and returns the workers sorted by ID.
- `choose_owners()`: one empty list per live worker in ascending ID order,
  then each shard any worker holds, in ascending order, goes to the live
  holder with the fewest shards so far (ties: lowest ID). A shard with no live
  holder goes to `unavailable`.
- Each round: `ping_down_workers()` sends `Ping` to every non-live worker
  (all started with `.future(timeout=PING_TIMEOUT_SEC)` before any result is
  read, collected in ID order). Then `run_round()` assigns shards, starts one
  `Train` future per worker with a non-empty assignment (`timeout=
  TRAIN_TIMEOUT_SEC`), and collects them in ID order. `DEADLINE_EXCEEDED`
  prints `timed out` and leaves the worker live; any other error marks it down.
  Fewer updates than the quorum (half of all registered workers, rounded up)
  skips the round and keeps the old model.
- `shutdown_workers()` sends `Shutdown` to every worker, live or not, one at a
  time with `timeout=SHUTDOWN_TIMEOUT_SEC`, ignores errors, and closes each
  channel. Then the coordinator stops its own server (`grace=1`).

## Design choices not dictated by the spec

1. **The deadline check is inside the lock.** The spec has the lock cover
   loading, printing and training, then says to check `is_active()` "after
   training completes". If the check came after the lock was released, the
   next round's request (already waiting on the lock) could print `Training
   on shards` before this one prints `Deadline passed`. The expected output
   of provided tests 15 and 17 has `Deadline passed` first, so the check
   stays inside. Moved after the lock (W5 below), it still passed both runs
   of both suites: the race is narrow, and real only by this reasoning.
2. **The shard check comes before the lock**, so a bad request is rejected
   at once instead of waiting behind a slow training. No test depends on it.
3. **Quorum is `max(1, ceil(n / 2))`.** The same as the spec's for any
   `n >= 1`; with zero workers it skips each round instead of averaging
   nothing (`federated_average()` raises on an empty dict).
4. **Shutdown requests go out one at a time.** A live worker answers at once
   and a port with nothing listening fails at once (measured below), so
   concurrency would save nothing measurable. A worker that hung would cost
   up to `SHUTDOWN_TIMEOUT_SEC` each.
5. **`WorkerInfo.shard_ids` is sorted on arrival**, as its comment requires.
   `worker.py` already sorts them, so this changes nothing in practice.

## gRPC behavior, measured

Each item was run in the course container on 11-30 or 12-01, with toy
servers on the real `federated.proto` or with this implementation.

- **Two servers can share a port, silently.** gRPC Python sets
  `SO_REUSEPORT` on its listening sockets. Two servers both bound
  `localhost:6123` without an error (`add_insecure_port` returned 6123 for
  both), and six fresh client connections split 3/3 between the two
  processes. So a worker or coordinator left running from an earlier run
  answers some of a new run's requests, and the new run fails in ways that
  make no sense. Kill strays (`pkill -f worker.py`, `pkill -f coordinator.py`)
  or use another `port_base`. With `options=[("grpc.so_reuseport", 0)]`
  passed to `grpc.server()`, the second bind fails instead (`RuntimeError:
  Failed to bind`, logged as "Address already in use"). This is also why the
  provided suite can reuse ports 2000-2006 test after test: the minute-long
  port linger in AGENTS.md is a C-server problem.
- **`wait_for_ready`:** with nothing listening, a default call failed with
  `UNAVAILABLE` after 0.00 s. With `wait_for_ready=True` and the server
  started 1.5 s later, it succeeded after 2.60 s: gRPC retries the connection
  with backoff (1 s, then longer), as the spec warns.
- **Futures:** `stub.Train.future()` returned after 0.000 s; `result()`
  waited for the reply (1.00 s against a handler that sleeps 1 s).
- **Stopping the server inside `Shutdown()`:** a handler calling
  `server.stop(1).wait()` hung for the 1 s grace period, and the caller got
  `UNAVAILABLE` ("Cancelling all calls") instead of a reply.
- **Deadlines:** a 0.5 s timeout against a 1.5 s handler raised
  `DEADLINE_EXCEEDED` at 0.50 s. The handler ran to completion anyway, and
  `context.is_active()` returned `False` when it finished. The worker
  answered a `Ping` right after: slow is not dead. A call to a port with
  nothing listening raised `UNAVAILABLE` at once.
- **Concurrent handlers:** two overlapping `Train` calls ran at the same time
  on two server threads (`ThreadPoolExecutor-0_0` and `-0_1`). Hence the lock.
- **`--down R1-R2`** covers rounds `R1` to `R2 - 1`; `--down 3-` every round
  from 3. The interceptor touches only `Train` and `Ping`, so a "down" worker
  still answers `Shutdown` and exits.
- **Timing budget.** Training costs about 0.14 ms per sample (0.11 s for all
  800), evaluation 9 ms. A slow round holds a worker's lock for 3 s; the next
  round's request arrives about 2 s in, waits about 1 s for the lock and
  still makes its 2 s deadline. A worker slow in two rounds in a row, though,
  also times out in the round after (3 runs of 3, with no fault scripted for
  that round): by the arithmetic, the third request gets the lock at about
  6.1 s, just past its deadline at about 6.05 s. The extra tests never script
  two slow rounds in a row.
- **A worker slow in the final round** prints `Worker <id> shutting down`
  before its `Deadline passed` line (3 runs of 3). `server.stop(grace=1)`
  returns while the training thread is still sleeping, and Python waits for
  that thread at exit. Extra test 10 doesn't check that worker's output.
- **Output buffering.** testius runs every process on a pty, so `print()` is
  line-buffered there; through a pipe it's block-buffered (`kill_after.py`
  runs its worker with `python3 -u`).

## Extra tests

`test_cases/extra/make_tests.py` writes `tests_extra.json` and `output/` from
a table of scenarios. Its `simulate()` is a sequential model of the spec with
no gRPC and no threads, calling `fl_model` in the coordinator's order, so its
accuracies are the real ones. `make_tests.py --check` runs it on the provided
tests' scenarios: it reproduces all 51 of their expected files byte for byte.
To add a test, add a scenario and rerun it (after `make`, in the container).

| # | Test | Checks |
| --- | --- | --- |
| 1 | Coordinator starts after its workers | `wait_for_ready` on `Register` (3 s late) |
| 2 | Coordinator waits without busy waiting | `measure.py`: coordinator CPU < 1.5 s (0.12 s measured; a spin loop burns the 3 s wait) |
| 3 | Reverse registration, IDs 9, 6, 4 | Sorted listing and assignment; IDs not from 1 |
| 4 | A single worker | Quorum 1, all 800 samples |
| 5 | Five workers, uneven holdings | Assignment with 5 workers |
| 6 | A worker assigned no shards | No `Train` for an empty list; unheld shards aren't unavailable |
| 7 | `choose_owners()` edge cases | Unsorted holdings, empty holdings, gaps, 6 workers × 3 copies, ties, arguments unchanged |
| 8 | Train requests run concurrently | `measure.py`: coordinator done within 6 s (3.3 s measured; one at a time takes 8 s+) |
| 9 | Slow in round 1 | Timeout, then normal training after the lock frees |
| 10 | Slow in the final round | Clean shutdown while a worker is still training |
| 11 | Quorum of 3 with five workers | 3 of 5 completes, 2 of 5 skips |
| 12 | Unreachable from round 1 | Failover from round 2, silent failed Pings, Shutdown still sent |
| 13 | Every worker unreachable | `Assignment {}`, all shards unavailable, no Train sent, "0 of the 1" |
| 14 | Down twice, back twice | Two `--down` ranges; rejoin in the round it answers |
| 15 | Failure messages in ID order | Fast `UNAVAILABLE` from workers 2 and 4, slow timeout from 1: printed 1, 2, 4 |
| 16 | Worker trains one at a time | `lock_driver.py`: overlapping Trains finish in request order |
| 17 | A worker process really crashes | `kill_after.py` SIGKILLs worker 2: `UNAVAILABLE` from a dead port, Shutdown error ignored |
| 18 | Six workers, overlapping failures | Quorum 3, failover with three copies, rejoin |

Helpers in `test_cases/extra/resources/`: `measure.py` (wall and CPU time of
a command), `kill_after.py` (SIGKILL a worker at a known point),
`lock_driver.py` (a stand-in coordinator for test 16), `owners_extra.py`
(test 7). The wrappers give their child `PR_SET_PDEATHSIG`, so a timed-out
test can't leave a process on its port.

**What the spec leaves open.** Where the owner's code differs on these, it's
a difference, not a bug:

| Test | Expects | Spec says |
| --- | --- | --- |
| 2 | Under 1.5 s of CPU | "may not busy wait"; a loop that sleeps between checks would pass |
| 7 | `choose_owners()` leaves its arguments unchanged (in-place sorting allowed) | Nothing; it matters only if `holders` shares lists with `WorkerInfo`, as here |
| 8 | Done within 6 s | "All workers must train at the same time" |
| 10 | All processes exit; the slow worker's output isn't checked | Nothing about a slow worker at shutdown |

## Classic mistakes, and which tests catch them

Copies of this implementation with one mistake each, both suites run twice
on each (12-01). Every variant failed the same tests in both runs except W3,
which is a race. "P" is a provided test, numbers alone are extra tests. The
bold ones pass every provided test.

| Variant | Mistake | Provided | Extra failures | What you see |
| --- | --- | --- | --- | --- |
| W1 | `Shutdown()` calls `server.stop(1).wait()` itself | P1-P3 | 8, 16 | The driver prints `Shutdown failed with status UNAVAILABLE: Cancelling all calls`. The coordinator ignores the error, but each Shutdown now takes ~1 s: extra 8 took 8.1 s |
| W2 | Registers before `server.start()` | **17/17** | none | Nothing: no request reaches a worker before every worker has registered |
| W3 | No `wait_for_ready=True` on `Register` | 1-4 timeouts, varying | 1 every run, plus 1-2 others | A worker that starts before its coordinator dies with `UNAVAILABLE ... Connection refused`, and the coordinator waits forever for it. P3, meant for this, passed both runs: the driver's fake coordinator came up first |
| W4 | No lock in `Train()` | P15, P17 | 8, 9, 11, 15-18 | `Round 3: Training` before `Round 2: Deadline passed`; the lock driver sees `round 2, round 1` |
| W5 | Deadline check after releasing the lock | **17/17** | none | Nothing in 2 runs of each suite (design choice 1) |
| W6 | Lock taken after the `Training on shards` print | P15, P17 | 8, 9, 11, 15, 17, 18 | The next round's `Training` line jumps ahead of `Deadline passed`. Extra 16 passes: the finishing order is unchanged |
| W7 | No `is_active()` check | P15, P17 | 8, 9, 11, 15, 17, 18 | No `Deadline passed` line |
| C1 | Waits on each `Train` before sending the next | **17/17** | 8 | `Took 10.1 s, limit 6 s` |
| C2 | Results handled as they arrive (polling `done()`) | **17/17** | 15 | `Worker 1 timed out` printed after `Worker 2 is down` and `Worker 4 is down` |
| C3 | Quorum counts live workers only | P17 | 13 | A round with no live workers has quorum 0: `ValueError: Cannot average zero updates` |
| C4 | Quorum rounded down (`n // 2`) | **17/17** | 11 | With five workers, `Round 4: 2 updates, ...` instead of `Skipped, received 2 of the 3 updates required`. Every provided test has 2 or 4 workers |
| C5 | Timed-out worker marked down | P9, P11, P15, P17 | 8-11, 15, 17, 18 | `Worker 3 is down`, then `is back up` the next round, where `timed out` belongs |
| C6 | Pings every worker, not just down ones | 11 of 17 | 16 of 18 | Every live worker prints `Round N: Ping received` each round |
| C7 | Workers assigned nothing left out of the assignment | **17/17** | 6, 7 | `Assignment {1: [0, 2, 3], 3: [1]}`. No provided case gives a live worker an empty list |
| C8 | Shutdown sent only to live workers | P10, P13, P14 (timeouts) | 12, 18 (timeouts) | A worker still down at the end never exits |
| C9 | Shutdown errors not caught | **17/17** | 17 | Traceback ending `StatusCode.UNAVAILABLE`. `--down` never blocks `Shutdown`, so only a really dead worker raises |
| C10 | Busy wait in `wait_for_workers()` | **17/17** | 2 | `Used 3.31 s of CPU time, limit 1.5 s` |

## Oral-exam Q&A

- **Why a `threading.Event` for shutdown?** `Shutdown()` runs on a server
  thread and `run_worker()` on the main thread; an event lets one block until
  the other says go, without polling. Stopping the server inside `Shutdown()`
  would cancel that very call before its reply goes out (measured above).
- **What does `grace=1` do?** New requests are refused at once; requests in
  progress get up to 1 s to finish, then are cancelled. `.wait()` blocks until
  the server is fully stopped. A handler thread still running keeps going,
  and Python waits for it at exit.
- **Why must the worker register after `server.start()`?** Registration tells
  the coordinator where to send requests. Nothing in the provided flow
  contacts a worker before all have registered, so registering first passes
  every test, which is exactly why it's an oral-exam question.
- **Why `wait_for` and not one `wait()`?** `wait()` can return without the
  condition being true (several registrations, spurious wakeups). `wait_for`
  is the `while not condition: wait()` loop. `notify_all()` vs `notify()`:
  only the main thread waits, so either works.
- **How do futures make the workers train in parallel?** `.future()` sends
  the request and returns at once, so every worker has its request before the
  coordinator waits on any. Waiting in ID order costs nothing: the total wait
  is the slowest worker's, whatever the order.
- **Why treat `DEADLINE_EXCEEDED` differently from `UNAVAILABLE`?** A
  deadline only says no reply came in time; the worker may be fine and busy
  (it answered a Ping right after, above). `UNAVAILABLE` says it couldn't be
  reached at all. A slow worker stays live and gets its next Train request
  as usual; marking it down would report a failure that didn't happen.
- **Why count registered workers for the quorum, not live ones?** Otherwise
  the bar drops as workers fail: with 2 of 4 down, a single update would pass
  a quorum of 1, which is what the quorum exists to prevent.
- **Why ping before `choose_owners()`?** So a worker that's back is assigned
  shards in the same round. Ping only non-live workers: live ones prove
  themselves through `Train`.
- **What happens to a timed-out worker's late result?** It's discarded: the
  coordinator stopped waiting, and the next round already started from a
  model that doesn't include it. `is_active()` lets the worker skip sending
  it.
- **Why the lock, and why before the print?** Without it a slow worker starts
  the next round's training on top of the late one, falling further behind.
  Taking it before the print keeps each round's lines together in order.
- **Is `Register()` thread-safe?** The server runs it on up to 4 threads at
  once; every access to `self.workers` happens under the condition's lock.
  After `wait_for_workers()` returns, the main thread works on its own sorted
  list.

## Layout

```
claudes-impl/
  coordinator.py, worker_impl.py   the two EDIT files, complete
  Makefile                         starter + test-extra, test-all
  NOTES.md                         this file
  .gitignore                       generated gRPC code, test_results/
  test_cases/extra/                18 extra tests, make_tests.py, resources/
  (everything else)                unmodified starter
```
