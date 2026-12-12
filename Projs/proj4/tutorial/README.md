# proj4 primer: Python threads, protobuf and gRPC (for someone who knows C threads)

Small programs, one idea each, built on a toy `Calc` service. None of this is
proj4 code. Each lesson says which proj4 task uses it; putting it together is
your part.

Run everything in the devcontainer:

```sh
cd Projs/proj4/tutorial
make                     # generates toy_pb2.py / toy_pb2_grpc.py from toy.proto
python3 00_cond_event.py # and so on
```

**Predict each output before you run it.** What I got is in the folded
sections.

## The big picture: who runs what

Both proj4 programs are a gRPC **server** (others call it) and a gRPC
**client** (it calls others). The server runs each incoming request on a
thread from its pool, so each process has a main thread plus pool threads:

| Process | Thread | Runs | Waits on / talks to the others with |
|---|---|---|---|
| coordinator | main | startup, `wait_for_workers()`, the rounds, shutdown | a `Condition` (wait until enough workers registered) |
| coordinator | server pool (4) | `Register()`, possibly several at once | the same `Condition` (record a worker, wake main) |
| worker | main | start server, register, wait, stop server | an `Event` (wait for the shutdown signal) |
| worker | server pool (4) | `Train()`, `Ping()`, `Shutdown()` | the `Event` (`Shutdown` sets it); a `Lock` in `Train()` (Part 2) |

Replies arrive in random order, but the tests diff your output exactly. So
collect everything first, then print in a fixed order (by worker ID).

---

## Lesson 1: Python threads, for a C programmer

| C | Python |
|---|---|
| `pthread_create` / `pthread_join` | `t = threading.Thread(target=f, args=(x,))`, `t.start()`, `t.join()` |
| mutex lock ... unlock | `with lock:` (unlocks even if the block raises an exception) |
| mutex + condvar | `threading.Condition()`: the lock is built in |
| flag + mutex + condvar broadcast | `threading.Event()` |

The spec names both of the next two: an `Event` for the worker's shutdown
(P1 T1) and a `Condition` for registration (P1 T4).

### Condition: wait until shared data passes a test

A `Condition` is a C mutex and condvar in one object. The rules are the same
as in C.

| C | Python |
|---|---|
| `pthread_mutex_lock` ... `unlock` | `with cond:` ... end of the block (also on `return` or an exception) |
| `pthread_cond_wait(&cv, &m)` | `cond.wait()` |
| `while (!test) pthread_cond_wait(...)` | `cond.wait_for(lambda: test)` |
| `pthread_cond_timedwait` | `cond.wait(timeout=s)`, `cond.wait_for(test, timeout=s)` |
| `pthread_cond_signal` / `broadcast` | `cond.notify()` / `cond.notify_all()` |

**What `wait_for(test)` does** (it's 10 lines in `threading.py`):
1. Check the test. If it's true, return at once without sleeping.
2. If it's false, release the lock and sleep. Other threads can take the lock now.
3. When a `notify` wakes it, take the lock back and go to step 1.

It returns while holding the lock, and gives back the test's last value:
`True`, or `False` if a timeout ran out first.

**The pattern always has two sides:**

```python
cond = threading.Condition()
items = []                      # shared: touch it only inside `with cond:`

# side 1: change the data
with cond:
    items.append(x)
    cond.notify_all()           # "the data changed, re-check your test"

# side 2: wait for the data to be ready
with cond:
    cond.wait_for(lambda: len(items) >= n)
    ...                         # the test is true AND you hold the lock: safe to read items
```

**Rules** (each one checked in the course image):
- **Notify after every change the waiter cares about.** A notify isn't
  stored: if nobody is waiting yet, it's lost, as in C. That's fine, because
  the waiter checks the test before it sleeps. But if nobody notifies at all,
  the waiter sleeps forever, and no error tells you.
- **Hold the lock to wait or notify.** Without it Python raises
  `RuntimeError: cannot notify on un-acquired lock` (or `cannot wait`).
- **Read the shared data under the lock too.** Build the result you need
  (a copy, a sorted list) before you leave `with cond:`. Reading it outside
  is a race.
- **`notify()` wakes one waiter, `notify_all()` wakes all of them.** With a
  single waiter they're the same; `notify_all()` is the safe default.
- **A `return` inside `with cond:` releases the lock**, so you can return the
  result from inside the block.

### Event: a one-way "it happened" flag

An `Event` is a `Condition` plus a bool, already put together for you. This
is roughly the code in `threading.py`:

```python
class Event:
    def __init__(self):
        self._cond = Condition(Lock())
        self._flag = False

    def set(self):
        with self._cond:
            self._flag = True
            self._cond.notify_all()

    def wait(self, timeout=None):
        with self._cond:
            if not self._flag:
                self._cond.wait(timeout)
            return self._flag
```

| Call | What it does |
|---|---|
| `ev.set()` | Sets the flag to True and wakes every waiter. Returns at once; the caller keeps running. |
| `ev.wait()` | Returns at once if the flag is already True. Otherwise sleeps until someone calls `set()`. |
| `ev.wait(timeout=s)` | The same, but gives up after `s` seconds. Returns the flag: `True`, or `False` on a timeout. |
| `ev.is_set()` | Reads the flag without waiting. |
| `ev.clear()` | Sets the flag back to False. proj4 doesn't need it. |

The difference from a bare condvar: **`set()` is remembered.** If `set()` runs
before `wait()`, `wait()` returns at once. You don't add a lock, a flag or a
loop, because the Event has all three inside.

### Which one?

| You wait for... | Use |
|---|---|
| one thing to happen, with no data attached ("shut down now") | `Event` |
| shared data to reach some state ("n items have arrived") | `Condition` |

An Event can't protect the data or count anything: you'd still need a lock
and an "is it n yet?" check. A Condition gives you both in one object.

### Run it: `00_cond_event.py`

```sh
python3 00_cond_event.py          # both demos
python3 00_cond_event.py forget   # the guests never call notify_all()
```

<details><summary>What I got</summary>

```
0.0s  MainThread --- Condition: MainThread waits until 3 guests have arrived
0.0s  MainThread waiting (holding no lock while asleep)
0.5s  ann      arrived, 1 so far
1.0s  bob      arrived, 2 so far
1.5s  cy       arrived, 3 so far
1.5s  MainThread wait_for returned True, arrived = ['ann', 'bob', 'cy']

0.0s  MainThread --- Event: MainThread waits until another thread says 'stop'
0.0s  MainThread is_set() = False, calling wait(timeout=0.5)
0.5s  MainThread wait returned False: timed out, flag still False
0.5s  MainThread calling wait()
1.5s  stopper  calling set()
1.5s  stopper  set() returned, I keep running
1.5s  MainThread wait returned True
1.5s  MainThread wait again returned True at once: the flag stays set
```

`forget` mode:

```
...
1.5s  cy       arrived, 3 so far
3.0s  MainThread wait_for returned True, arrived = ['ann', 'bob', 'cy']
```

</details>

What to notice:
- MainThread is inside `with cond:` from 0.0 s to 1.5 s, yet each guest
  takes the same lock. That's step 2: `wait_for` releases the lock while it
  sleeps.
- Main also woke at 0.5 s and 1.0 s, found the test false and went back to
  sleep. You only see the wake-up that passed.
- In `forget` mode everyone is there at 1.5 s, but main sleeps until the 3 s
  timeout. Without a timeout it never wakes: I ran that case under
  `timeout 4`, and it was killed.
- The two lines at 1.5 s, `set() returned` and `wait returned True`, can come
  in either order. `set()` wakes main but doesn't pause the stopper thread.

### The GIL and thread pools

**The GIL.** Only one thread runs Python code at a time, but Python can switch
threads at any point. So:
- races still happen, and shared data still needs a lock;
- threads that are waiting (sleep, network, an RPC) do overlap, which is all
  proj4 needs.

**Thread pools.** The same as in C: one producer, worker threads that sleep
until a job arrives, and a queue between them. Python's
`concurrent.futures.ThreadPoolExecutor` adds two things:
1. A job is a function call: `pool.submit(f, x)` queues "run `f(x)`".
2. You get the result back: `submit` returns a **future** (Lesson 3).

Also, its queue has no size limit, so `submit` never blocks.

**In proj4** you create one pool and hand it to gRPC:
`grpc.server(futures.ThreadPoolExecutor(max_workers=SERVER_THREADS), interceptors=...)`.
gRPC is the producer: it queues each incoming request. The pool threads run
your servicer methods. You never call `submit` yourself.

---

## Lesson 2: Protobuf: `toy.proto` and `01_protobuf.py`

A `.proto` file is a shared header that both programs are compiled against:

| proto | Meaning |
|---|---|
| `message SquareRequest { int32 job_id = 1; repeated double numbers = 2; }` | a struct type, like an OCaml record |
| `= 1`, `= 2` | the field's number. Only numbers are sent, never names |
| `repeated` | a list field |
| a field you never set | reads as its default: `0`, `0.0`, `""`, empty list |
| `service Calc { rpc Square(...) returns (...); }` | the functions one program offers the other |

`make` runs `protoc`, which writes:
- `toy_pb2.py`: one class per `message`
- `toy_pb2_grpc.py`: `CalcStub` (client side), `CalcServicer` (server base class), `add_CalcServicer_to_server`
- `toy_pb2.pyi`: type hints. **The easiest file to read** to see a class's
  fields. Open proj4's `code/federated_pb2.pyi` too.

Run `01_protobuf.py`. Predict lines 3, 4, 5 and 7.

<details><summary>What I got</summary>

```
1. print(req) shows protobuf's text format:
job_id: 7
numbers: 3
numbers: 1.5
delay_sec: 0.5
2. req.job_id = 7, req.delay_sec = 0.5
3. req.numbers = [3.0, 1.5], type RepeatedScalarContainer
   list(req.numbers) = [3.0, 1.5], type list
   sorted(req.numbers) = [1.5, 3.0]
4. req.numbers = [...] raised AttributeError: Assignment not allowed to map, or repeated field "numbers" in protocol message object.
5. empty: job_id=0, numbers=[], delay_sec=0.0
6. serialized to 37 bytes: b'\x08\x07\x12\x18...'
   parsed back as a SquareRequest: equal to req? True
7. the same bytes as a SquareReply: job_id=7, squares=[3.0, 1.5, 4.0]
```
- 3: a repeated field acts like a list but isn't one. Use `list(...)` or
  `sorted(...)` to get a real list.
- 4: set a repeated field in the constructor (`numbers=[...]`) or with
  `.append()`/`.extend()`. You can't assign to it.
- 5: an empty message is valid. `TrainReply()` is a real reply full of zeros.
- 7: the bytes only say "field 1 = 7, field 2 = [...]". `SquareReply` has a
  field 1 and a field 2 too, so it reads them under its own names. That's why
  field numbers must match on both sides.
</details>

**In proj4:** `fl_model` wants plain lists (line 3). The `Training on shards`
message wants a sorted list (line 3). Replies are built with the constructor
(line 4).

---

## Lesson 3: gRPC: `02_server.py` and `02_client.py`

An RPC is a function call that runs in another process:
- the **servicer** (server side) implements the functions;
- the **stub** (client side) has the same functions. Calling one sends the
  request and waits for the reply;
- a failed call raises `grpc.RpcError`. `e.code()` says why: a
  `grpc.StatusCode`, which you compare with `==`.

### Server

```python
server = grpc.server(futures.ThreadPoolExecutor(max_workers=4))   # + interceptors=... in proj4
toy_pb2_grpc.add_CalcServicer_to_server(CalcServicer(), server)
server.add_insecure_port(f"localhost:{port}")
server.start()            # returns at once; the pool threads serve from now on
...                       # main thread waits for whatever it needs
server.stop(1).wait()     # 1 s grace period; stop() returns an Event, set once fully stopped
```

Inside a servicer method:
- `request` is the message the client sent. Return the reply message.
- `context.abort(grpc.StatusCode.X, "why")` **raises**: the client gets
  status X, and nothing after it runs.
- `context.is_active()` is `False` once the client has stopped waiting (for
  example, its deadline passed).
- Several calls can run at once on different pool threads. Shared state needs
  a lock.

The toy server's main thread waits for Ctrl-C. A proj4 worker's main thread
waits for the `Shutdown` RPC instead (an `Event`). An **interceptor** runs on
every request before your method does. The course's `FaultInterceptor` makes
calls fail or slow down on cue; you only pass it to `grpc.server()`.

### Client

```python
channel = grpc.insecure_channel(f"localhost:{port}")   # doesn't connect until the first call
stub = toy_pb2_grpc.CalcStub(channel)
reply = stub.Square(request)                            # blocks until the reply arrives
reply = stub.Square(request, timeout=0.5)               # deadline: fail if no reply in 0.5 s
reply = stub.Square(request, wait_for_ready=True)       # wait for the server to come up
call  = stub.Square.future(request, timeout=1)          # send now, return at once
reply = call.result()                                   # wait; raises RpcError on failure
channel.close()                                         # or use 'with', as the file does
```

Use one channel per server for every call to it. A servicer method can also
be a client: it can open a channel to a port it just read from a request.

### Futures

`stub.Square.future(...)` sends the request and gives you a **future** right
away. `call.result()` blocks until the reply is in, then returns it, or raises
the call's error. (In OCaml terms, it's a `Lazy.t` whose work already started
on another machine, and `result()` is `Lazy.force`.)

Send every request first, then wait on each in a fixed order. That costs
nothing: every server works while you wait on the first one. Demo 4 shows it.

### Run it

Terminal 1: `python3 02_server.py`. Terminal 2: `python3 02_client.py`. Predict
each client line, then read the server's terminal.

<details><summary>What I got: client</summary>

```
1. job 1 -> [1.0, 4.0, 9.0]
2. failed with StatusCode.INVALID_ARGUMENT, details 'no numbers to square'
3. failed after 0.5s with StatusCode.DEADLINE_EXCEEDED
4. sent 4 requests in 0.00s
4. job 11 -> [121.0] at 1.0s
4. job 12 -> [144.0] at 1.0s
4. job 13 -> [169.0] at 1.0s
4. job 14 -> [196.0] at 1.0s
5. job 21 -> [25.0]
5. job 22 failed: INVALID_ARGUMENT
5. job 23 took too long
```
</details>

<details><summary>What I got: server</summary>

```
Calc server listening on port 50061, Ctrl-C to stop
[ThreadPoolExecutor-0_0] job 1: started
[ThreadPoolExecutor-0_0] job 1: done
[ThreadPoolExecutor-0_0] job 2: started
[ThreadPoolExecutor-0_0] job 3: started
[ThreadPoolExecutor-0_0] job 3: client is gone, dropping the result
[ThreadPoolExecutor-0_0] job 14: started
[ThreadPoolExecutor-0_1] job 12: started
[ThreadPoolExecutor-0_2] job 13: started[ThreadPoolExecutor-0_3] job 11: started

[ThreadPoolExecutor-0_0] job 14: done
[ThreadPoolExecutor-0_1] job 12: done
[ThreadPoolExecutor-0_2] job 13: done[ThreadPoolExecutor-0_3] job 11: done

[ThreadPoolExecutor-0_0] job 21: started
[ThreadPoolExecutor-0_0] job 21: done
[ThreadPoolExecutor-0_3] job 22: started[ThreadPoolExecutor-0_2] job 23: started

[ThreadPoolExecutor-0_2] job 23: client is gone, dropping the result
Calc server stopped
```
</details>

What to notice:
- **Job 2** printed `started` but never `done`, because `abort()` raised.
- **Job 3:** the client gave up at 0.5 s, but the server thread still slept
  its full 2 s, then found `is_active()` false. Giving up on a call doesn't
  stop the work.
- **Jobs 11-14** ran on four pool threads at once. All four replies arrived at
  1.0 s, even though the client waited on them in order.
- **Job 23:** a deadline error comes out of `result()` like any other. Give
  each future its own `try`.
- **Merged lines** (`job 13: started[ThreadPoolExecutor-0_3] job 11: started`):
  `print()` writes the text and the newline separately, so two threads
  printing at once can merge lines. If two threads must print in a set order,
  both prints have to be inside the same lock.

### No server, or not yet

`python3 02_client.py 50099 nobody` calls a port where nothing listens:

```
6. wait_for_ready=False: failed after 0.0s with StatusCode.UNAVAILABLE
6. wait_for_ready=True: failed after 3.0s with StatusCode.DEADLINE_EXCEEDED
```
By default the call fails at once with `UNAVAILABLE`. With
`wait_for_ready=True` it waits for the server to come up (here until its 3 s
deadline).

`python3 02_client.py 50062 wait`, then start `python3 02_server.py 50062`
about 2 s later:

```
7. calling with wait_for_ready=True; start the server now
7. job 7 -> [49.0] after 2.3s
```
The extra ~0.3 s is gRPC waiting before it retries (the spec mentions it).

| Status code | Meaning |
|---|---|
| `INVALID_ARGUMENT` | the server called `context.abort()` with it |
| `DEADLINE_EXCEEDED` | no reply before `timeout=` ran out: slow, maybe still alive |
| `UNAVAILABLE` | nobody answered: process dead or wrong port. The `--down` fault fakes this |
| `UNKNOWN` | the servicer method raised an exception: a bug (Lesson 4b) |

---

## Lesson 4: Where C habits mislead you

### 4a. `03_exit_waits.py`: the process waits for its threads

In C, returning from `main` kills every thread. Predict what Python does:

```sh
time python3 03_exit_waits.py thread
time python3 03_exit_waits.py grpc
```

<details><summary>What I got</summary>

```
[0.0s] end of main
[3.0s] thread: done sleeping          real 3.0 s

[0.5s] client: DEADLINE_EXCEEDED
[0.5s] server: stop(1).wait() returned
[0.5s] end of main
[3.0s] server: handler done sleeping   real 3.0 s
```
Python waits for running threads, pool threads included, before the process
exits. Also, `stop(1).wait()` returned at once even though the handler was
still running: once a call's deadline has passed, gRPC no longer counts it as
running, so the grace period doesn't wait for it.
</details>

**In proj4:** a worker that's slow in the last round prints `Worker N shutting
down`, then keeps running until its training ends.

### 4b. `04_silent_error.py`: a crash in a servicer method is silent

In C, a crash in one thread kills the whole process. Predict what this prints:

```sh
python3 04_silent_error.py
python3 04_silent_error.py debug
```

<details><summary>What I got</summary>

```
client: job 0 failed with UNKNOWN: Exception calling application: division by zero
client: job 5 worked
server is still fine, and stopped normally
```
Nothing at all on stderr: gRPC swallows the traceback. The server keeps going,
and only the client learns something went wrong. With `debug`, which calls
`logging.basicConfig()`, the traceback shows up:
```
ERROR:grpc._server:Exception calling application: division by zero
Traceback (most recent call last):
  ...
```
</details>

**In proj4:** a bug in your `Train()` prints nothing on the worker. In Part 1
the coordinator crashes with `UNKNOWN`. In Part 2 the bug shows up as `Worker N
is down`. While debugging, put `import logging; logging.basicConfig()` at the
top of `worker_impl.py`. Remove it before running the tests.

---

## Which lesson feeds which proj4 task

| proj4 task | Lessons |
|---|---|
| P1 T1: worker start and shutdown | 1 Event, 3 server, `stop(grace).wait()` |
| P1 T2: `Train()` | 2 (repeated fields, sorting), 3 `abort()` |
| P1 T3: register | 3 client, `wait_for_ready` (demos 6, 7) |
| P1 T4: coordinator registration | 1 Condition, 3 (a channel opened inside a servicer) |
| P1 T5: `choose_owners()` | plain Python |
| P1 T6: training rounds | 3 futures, demo 4 |
| P2 T1: deadlines and failures | 3 demos 3 and 5, status codes |
| P2 T2, T3: quorum, failover | plain Python |
| P2 T4: late work | 1 Lock, 3 `is_active()` and merged lines, 4a |
| P2 T5: rejoining | the same as P2 T1, with `Ping` |

## Questions to answer before you write each piece

The design depends on these, and they're the kind the oral exam asks.

1. **P1 T1.** `Shutdown()` runs on a pool thread and `run_worker()` on the
   main thread. Which one stops the server, and why not the other?
2. **P1 T4.** Up to four `Register()` calls can run at once. What has to
   happen under the lock in `Register()`, and what in `wait_for_workers()`?
3. **P1 T6.** You wait on futures in worker-ID order. Why is that no slower
   than waiting in arrival order?
4. **P2 T1.** Which status code means "slow, maybe alive", and which means
   "down"?
5. **P2 T4.** Round 2's slow `Train()` holds the lock, and round 3's is
   waiting for it. Which of round 2's prints must come before round 3's
   `Training on shards` line, so which of them must be inside the lock?
6. **Shutdown.** Some workers may be dead at the end. What happens to your
   loop if one `Shutdown` call raises?

## Checking your work

- Run `make test testnum=N` after each task (the spec says which tests each
  task unlocks). Use `make test port_base=5000` if ports `2000-2006` are busy.
- A test that hangs for 20 s means a process didn't exit. Look for leftovers
  with `ps aux | grep -E 'worker|coordinator'` and kill them.
- Tests diff the output exactly. Remove debug prints and `logging` first.
- By hand: one terminal for `python3 coordinator.py 5000 2 3`, one per worker
  (`python3 worker.py 1 5001 5000 --shards 0,1,2,3`, and so on).
- Once the provided tests pass, `../claudes-impl/NOTES.md` explains how to run
  its extra tests on a copy of your code. They stand in for the hidden tests.
