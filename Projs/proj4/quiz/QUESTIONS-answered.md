# CSCI 4061 -- Project 4 Quiz (answered)

> Archived from the Canvas quiz page
> <https://canvas.umn.edu/courses/579183/quizzes/1258906>
>
> | | |
> |---|---|
> | **Due** | Wed Dec 2, 2026 11:59pm |
> | **Points** | 20 (20 questions, 1 pt each) |
> | **Available** | Nov 23, 2026 12:00am - Dec 2, 2026 11:59pm |
> | **Allowed attempts** | 10 |
> | **Time limit** | none |

> **Note:** Answered copy of `QUESTIONS.md`; every choice cites the spec (`desc/project4.md`) or the starter code (`code/`). Q6, Q7, Q9, Q11, Q13, Q18 and Q19 were also checked in the devcontainer with toy gRPC servers built from the real `federated.proto`, not a solution.

---

## Quiz Instructions

This quiz will cover some of the important elements of the Project 4 assignment specification and starter code. Start by reading the full [Project 4 Assignment](https://canvas.umn.edu/courses/579183/assignments/5763811) carefully. You should also look over the project starter code, particularly `federated.proto` and the comments in the provided Python files.

## Questions

### Question 1

Which of the following will you write as part of this project?

- [ ] Code to train a machine learning model on a set of samples
- [ ] Code to average several machine learning models together
- [ ] Code to make a worker fail at a specific round of training
- [X] None of the above

> **Why:** Spec, Introduction: "you will not write any machine learning code". Training and averaging are provided ("Provided Machine Learning Code": `fl_model.train(weights, samples)` and `fl_model.federated_average(updates)`), and so are the failures: the provided `faults.py` reads `worker.py`'s `--down`/`--slow-at` flags, and "There is nothing you need to add to your worker to make this work" ("Fault Injection"). Only `coordinator.py` and `worker_impl.py` are marked *EDIT*.

### Question 2

Which processes in the project's federated learning system act as gRPC servers?

- [ ] The coordinator only
- [ ] The workers only
- [X] Both the coordinator and the workers
- [ ] Neither. They communicate using TCP sockets directly.

> **Why:** Spec, "Remote Procedure Calls": "Notice that *both* programs act as gRPC servers". The coordinator implements the `Coordinator` service and each worker the `Worker` service. Task 1 creates a server in `run_worker()`, and Task 4 creates one in the coordinator's main block.

### Question 3

According to `federated.proto`, which remote procedure is called by a worker rather than by the coordinator?

- [ ] `Train`
- [ ] `Ping`
- [ ] `Shutdown`
- [X] `Register`

> **Why:** `federated.proto`: `service Coordinator` is commented "Implemented by the coordinator and called by workers" and holds only `rpc Register`. `service Worker` ("Implemented by each worker and called by the coordinator") holds `Train`, `Ping` and `Shutdown`. Spec, "Remote Procedure Calls": "Each worker calls `Register` once, when it starts."

### Question 4

How does the coordinator learn which data shards each worker holds?

- [ ] It reads this information from a configuration file when it starts.
- [X] Each worker reports the shards it holds when it registers.
- [ ] It sends each worker a copy of the shards it wants that worker to hold.
- [ ] It asks each worker at the start of every round.

> **Why:** Spec, "Shards and Replication": "The coordinator does not know ahead of time which worker holds which shard. It learns this when each worker starts up and *registers* itself." `RegisterRequest` carries `repeated int32 shard_ids = 3;` ("IDs of the data shards that this worker holds"). Choice 3 is backwards: "no worker's data is ever sent anywhere else" ("Federated Learning").

### Question 5

Why must a worker start its own gRPC server before it registers with the coordinator?

- [ ] Registration is performed by the worker's gRPC server.
- [ ] The coordinator rejects `Register` requests from workers without a server.
- [X] The coordinator may send requests to the worker as soon as the worker has registered.
- [ ] The order does not matter.

> **Why:** Spec, Task 3: "**The worker must register after its own server has started.** Otherwise, the coordinator could try to contact a worker that is not yet ready to answer." Choice 1 is wrong: registering is a client call from the worker to the coordinator's server, since `Register` belongs to the `Coordinator` service.

### Question 6

What is the effect of passing `wait_for_ready=True` when a worker calls `Register`?

- [ ] The call does not return until every worker has registered.
- [X] If the coordinator cannot be reached yet, the call waits for it to become available rather than failing immediately.
- [ ] The call returns immediately and the worker registers in the background.
- [ ] The coordinator waits for the worker's server to start before replying.

> **Why:** Spec, Task 3: "By default, a remote procedure call fails immediately when the server cannot be reached. Pass `wait_for_ready=True` when calling `Register` to instead wait until the coordinator becomes available". Checked: with nothing listening, a default call failed with `UNAVAILABLE` in 0.00 s. With `wait_for_ready=True` and the server started 1.5 s later, the call succeeded after 2.60 s; the extra second is the reconnect wait the spec mentions.

### Question 7

Why can't a worker's `Shutdown()` method stop the worker's gRPC server itself and wait for the server to finish stopping?

- [ ] Python does not allow a gRPC server to be stopped.
- [ ] Only the coordinator is permitted to stop a worker's server.
- [X] The server needs to stop *after* `Shutdown()` has sent its reply back to the coordinator.
- [ ] Trick question: This is the recommended way to stop the server.

> **Why:** Spec, Task 1 Hints: "Do not try to stop the server from inside of `Shutdown()`. The server needs to stay running until `Shutdown()` sends its response back to the coordinator and returns." The comment in `worker_impl.py`'s `Shutdown()` agrees: "the server still needs to deliver this method's reply. Instead, notify the thread running run_worker()". Checked: a toy `Shutdown()` that called `server.stop(1).wait()` hung for the 1 s grace period, and the caller got `UNAVAILABLE` ("Cancelling all calls") instead of a reply.

### Question 8

Say that four workers have registered with the coordinator. Workers 1 and 4 each hold shards 0 and 1, and no shards have been assigned yet. Following the algorithm you must use in `choose_owners()`, which workers are assigned shards 0 and 1?

- [ ] Worker 1 is assigned both shards.
- [ ] Worker 4 is assigned both shards.
- [X] Worker 1 is assigned shard 0 and worker 4 is assigned shard 1.
- [ ] Worker 4 is assigned shard 0 and worker 1 is assigned shard 1.

> **Why:** Spec, Task 5, on the same situation: "Shard 0 is held by workers 1 and 4, neither of which has any shards yet, so it goes to worker 1. Shard 1 is also held by workers 1 and 4, but worker 4 now has fewer shards, so it goes to worker 4." The rule: "Assign the shard to the worker that holds it and has been assigned the fewest shards so far. If several such workers are tied, choose the one with the lowest worker ID."

### Question 9

What does the expression `stub.Train.future(request)` do?

- [ ] It schedules the request to be sent at the start of the next round.
- [ ] It sends the request and waits for the worker's reply.
- [X] It sends the request and returns immediately, without waiting for the worker's reply.
- [ ] It creates a new thread that the coordinator must later join.

> **Why:** Spec, Task 6, "Concurrent Requests": `stub.Train.future(request)` "sends the request and **returns immediately**, without waiting for the reply. The object returned is called a *future*", and `result()` "waits until the reply has arrived". There is no thread for the caller to join. Checked against a toy `Train()` that sleeps 1 s: `future()` returned in 0.000 s and `result()` after 1.00 s.

### Question 10

Workers' replies to `Train` requests may arrive in any order. How must your coordinator ensure that its output is the same every time?

- [ ] By sending a request to one worker and waiting for its reply before sending a request to the next worker
- [X] By starting all of the requests, then waiting on and collecting their results in ascending order of worker ID
- [ ] By sleeping long enough for every reply to have arrived
- [ ] By sorting the lines of its output before it exits

> **Why:** Spec, Task 6: "Your coordinator must first start a `Train` request to every worker, and only then begin waiting for results"; "Consistent Results": "Always wait for and collect results in ascending order of worker ID. Note that waiting on the futures in this order costs nothing". Choice 1 breaks "**All workers must train at the same time.**"

### Question 11

To simulate failures for testing purposes, a worker is started with the flag `--down 3-6`. In which training rounds is this worker unreachable?

- [ ] Round 3 only
- [ ] Rounds 3 and 6 only
- [X] Rounds 3, 4, and 5
- [ ] Rounds 3, 4, 5, and 6

> **Why:** Spec, "Fault Injection": "`--down <R1>-<R2>`: The worker is unreachable from round `R1` up to, but not including, round `R2`", and the example `--down 3-6` worker "is unreachable in rounds 3, 4, and 5". `faults.py`'s `_is_down()` tests `round_num >= first_round and (end_round is None or round_num < end_round)`. Checked: a `FaultInterceptor` built from `parse_round_range("3-6")` is down in rounds [3, 4, 5] of 1-9.

### Question 12

In Part 2, a `Train` request to worker 3 fails with the status code `DEADLINE_EXCEEDED`. What should your coordinator do?

- [ ] Mark worker 3 as no longer live and print that it is down
- [X] Print that worker 3 timed out, leave it live, and use it again as normal in the next round
- [ ] Send the same request to worker 3 again and wait for a reply
- [ ] Immediately skip the round

> **Why:** Spec, Part 2 Task 1: "`grpc.StatusCode.DEADLINE_EXCEEDED`: No reply arrived before the deadline. The worker is slow, but may be perfectly healthy. Print `Round <round>: Worker <id> timed out`. The worker remains live and is used again as normal in the next round." Choice 1 is the rule for every other status code. Choices 3 and 4 are wrong: "the round continues using the replies of the other workers".

### Question 13

Why does the coordinator treat a request that times out differently from a request that fails with `UNAVAILABLE`?

- [ ] A request that times out is guaranteed to have been completed by the worker.
- [ ] `UNAVAILABLE` can only be caused by a bug in the coordinator.
- [X] A worker that fails to reply in time may simply be slow rather than failed, and the coordinator has no way to tell the difference.
- [ ] Trick question: Both are treated in exactly the same way.

> **Why:** Spec, Part 2 Task 1: a timeout means "The worker is slow, but may be perfectly healthy", while `UNAVAILABLE` is "the same status code a request fails with when the worker process has crashed or the network connection to it is broken" ("Fault Injection"). Checked: against a toy worker that takes 1.5 s, a 0.5 s deadline gave `DEADLINE_EXCEEDED`, yet the worker finished the request and then answered a `Ping`. A call to a port with nothing listening gave `UNAVAILABLE` at once. All the coordinator sees of the slow worker is that the deadline passed.

### Question 14

Five workers have registered with the coordinator, and two of them are currently down. How many replies must the coordinator receive in a round to meet its quorum requirement and train a new model?

- [ ] 2
- [X] 3
- [ ] 4
- [ ] 5

> **Why:** Spec, Part 2 Task 2: "The quorum is half of the total number of registered workers (whether live or not), rounded up, such as 2 for four workers and 3 for five workers." The two down workers still count, so it's 5 / 2 rounded up = 3.

### Question 15

What happens when the coordinator receives fewer replies than the quorum in round 4?

- [ ] The coordinator exits with an error.
- [ ] The coordinator repeats round 4 until enough replies are received.
- [ ] The coordinator averages together whatever replies it did receive.
- [X] The model is left unchanged and training continues with round 5.

> **Why:** Spec, Part 2 Task 2: below quorum, "the coordinator does not average or evaluate anything. Instead, it prints `Round <round>: Skipped, received <n> of the <quorum> updates required` in place of the round's final message, and the model is left unchanged. Training then continues with the next round number." `coordinator.py`'s TODO adds "and return the original model".

### Question 16

Worker 2 is marked as down during round 3. Both shards it holds are also held by other live workers. In which round are those shards first trained on by a different worker?

- [ ] Round 3, since the coordinator immediately resends the request to another worker
- [X] Round 4, when `choose_owners()` is next called
- [ ] Whichever round worker 2 next replies to a `Ping` request
- [ ] Never. The shards are unavailable for the rest of training.

> **Why:** Spec, Part 2 Task 3: "a worker that fails in the middle of a round is detected only when its request fails, so the shards assigned to it are missed for that one round. They are reassigned starting from the following round." That's because "`choose_owners()` is called at the start of every round". Choice 1 is wrong: nothing resends a failed request, and "the round continues using the replies of the other workers" (Part 2 Task 1).

### Question 17

What does it mean for a shard to be unavailable in a round?

- [ ] The shard's file is missing from the `test_cases/resources` directory.
- [ ] The worker assigned to the shard timed out in the previous round.
- [ ] More than one live worker holds the shard.
- [X] No live worker holds the shard.

> **Why:** Spec, Task 5: "`unavailable`: A list of the IDs of shards that no live worker holds"; Part 2 Task 3: "Any shard that is not held by any live worker is added to `unavailable`". In `owners_check.py part2`, "Both holders of shards 2 and 3 are down" prints `Unavailable shards: [2, 3]`. Choice 2 is wrong: a worker that times out stays live.

### Question 18

In Part 2, why must a worker's `Train()` method hold a lock while it trains?

- [ ] The gRPC server would otherwise crash.
- [ ] `fl_model.train()` modifies the list of weights it is given.
- [X] The worker's gRPC server uses several threads, so a new `Train` request could otherwise begin training while a slow, earlier request is still training.
- [ ] To prevent the coordinator from sending requests to two workers at once

> **Why:** Spec, Part 2 Task 4: "Because a gRPC server handles requests using a pool of threads, the worker will begin training for the new round before training on the old round completed", so "a worker should train on behalf of only one request at a time. Otherwise, a struggling worker is given even more work to do." Choice 2 is false: `fl_model.py` says of `train()`'s `weights`, "This list is not modified", and copies it with `new_weights = list(weights)`. Checked: two overlapping `Train` calls to a toy worker ran at the same time on two server threads (`ThreadPoolExecutor-0_0` and `-0_1`, both 0.01-1.01 s).

### Question 19

After training completes, a worker finds that `context.is_active()` returns `False`. In this project, what does this likely indicate?

- [ ] The worker has been shut down.
- [ ] The coordinator has crashed.
- [ ] Training failed and should be attempted again.
- [X] The request's deadline has passed, so the coordinator is no longer waiting for a reply.

> **Why:** Spec, Part 2 Task 4: "the result of training for a request whose deadline has passed is useless: the coordinator is no longer waiting for it. After training completes, check whether the request is still active by calling `context.is_active()`. If this returns `False`, print `Round <round>: Deadline passed, discarding update`". Checked: a toy `Train()` that outlived a 0.5 s deadline saw `context.is_active()` return `False` when it finished.

### Question 20

How does the coordinator find out that a worker it marked as down is reachable again?

- [ ] The worker calls `Register` again.
- [X] The coordinator sends a `Ping` request to each down worker at the start of every round.
- [ ] The coordinator sends a `Train` request to every worker in every round, whether live or not.
- [ ] It never does. A worker that is marked as down is never used again.

> **Why:** Spec, Part 2 Task 5: `ping_down_workers()` runs "at the start of every round, before `run_round()`" and sends "a `Ping` request containing the current round number to every worker that is not live". A reply means "mark it as live again and print `Round <round>: Worker <id> is back up`". Choice 1 is wrong: "Each worker calls `Register` once, when it starts". Choice 3 is wrong: "Only live workers are assigned shards" (Part 2 Task 3).
