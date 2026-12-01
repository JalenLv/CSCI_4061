# CSCI 4061 -- Project 4 Quiz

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

---

## Quiz Instructions

This quiz will cover some of the important elements of the Project 4 assignment specification and starter code. Start by reading the full [Project 4 Assignment](https://canvas.umn.edu/courses/579183/assignments/5763811) carefully. You should also look over the project starter code, particularly `federated.proto` and the comments in the provided Python files.

## Questions

### Question 1

Which of the following will you write as part of this project?

- [ ] Code to train a machine learning model on a set of samples
- [ ] Code to average several machine learning models together
- [ ] Code to make a worker fail at a specific round of training
- [ ] None of the above

### Question 2

Which processes in the project's federated learning system act as gRPC servers?

- [ ] The coordinator only
- [ ] The workers only
- [ ] Both the coordinator and the workers
- [ ] Neither. They communicate using TCP sockets directly.

### Question 3

According to `federated.proto`, which remote procedure is called by a worker rather than by the coordinator?

- [ ] `Train`
- [ ] `Ping`
- [ ] `Shutdown`
- [ ] `Register`

### Question 4

How does the coordinator learn which data shards each worker holds?

- [ ] It reads this information from a configuration file when it starts.
- [ ] Each worker reports the shards it holds when it registers.
- [ ] It sends each worker a copy of the shards it wants that worker to hold.
- [ ] It asks each worker at the start of every round.

### Question 5

Why must a worker start its own gRPC server before it registers with the coordinator?

- [ ] Registration is performed by the worker's gRPC server.
- [ ] The coordinator rejects `Register` requests from workers without a server.
- [ ] The coordinator may send requests to the worker as soon as the worker has registered.
- [ ] The order does not matter.

### Question 6

What is the effect of passing `wait_for_ready=True` when a worker calls `Register`?

- [ ] The call does not return until every worker has registered.
- [ ] If the coordinator cannot be reached yet, the call waits for it to become available rather than failing immediately.
- [ ] The call returns immediately and the worker registers in the background.
- [ ] The coordinator waits for the worker's server to start before replying.

### Question 7

Why can't a worker's `Shutdown()` method stop the worker's gRPC server itself and wait for the server to finish stopping?

- [ ] Python does not allow a gRPC server to be stopped.
- [ ] Only the coordinator is permitted to stop a worker's server.
- [ ] The server needs to stop *after* `Shutdown()` has sent its reply back to the coordinator.
- [ ] Trick question: This is the recommended way to stop the server.

### Question 8

Say that four workers have registered with the coordinator. Workers 1 and 4 each hold shards 0 and 1, and no shards have been assigned yet. Following the algorithm you must use in `choose_owners()`, which workers are assigned shards 0 and 1?

- [ ] Worker 1 is assigned both shards.
- [ ] Worker 4 is assigned both shards.
- [ ] Worker 1 is assigned shard 0 and worker 4 is assigned shard 1.
- [ ] Worker 4 is assigned shard 0 and worker 1 is assigned shard 1.

### Question 9

What does the expression `stub.Train.future(request)` do?

- [ ] It schedules the request to be sent at the start of the next round.
- [ ] It sends the request and waits for the worker's reply.
- [ ] It sends the request and returns immediately, without waiting for the worker's reply.
- [ ] It creates a new thread that the coordinator must later join.

### Question 10

Workers' replies to `Train` requests may arrive in any order. How must your coordinator ensure that its output is the same every time?

- [ ] By sending a request to one worker and waiting for its reply before sending a request to the next worker
- [ ] By starting all of the requests, then waiting on and collecting their results in ascending order of worker ID
- [ ] By sleeping long enough for every reply to have arrived
- [ ] By sorting the lines of its output before it exits

### Question 11

To simulate failures for testing purposes, a worker is started with the flag `--down 3-6`. In which training rounds is this worker unreachable?

- [ ] Round 3 only
- [ ] Rounds 3 and 6 only
- [ ] Rounds 3, 4, and 5
- [ ] Rounds 3, 4, 5, and 6

### Question 12

In Part 2, a `Train` request to worker 3 fails with the status code `DEADLINE_EXCEEDED`. What should your coordinator do?

- [ ] Mark worker 3 as no longer live and print that it is down
- [ ] Print that worker 3 timed out, leave it live, and use it again as normal in the next round
- [ ] Send the same request to worker 3 again and wait for a reply
- [ ] Immediately skip the round

### Question 13

Why does the coordinator treat a request that times out differently from a request that fails with `UNAVAILABLE`?

- [ ] A request that times out is guaranteed to have been completed by the worker.
- [ ] `UNAVAILABLE` can only be caused by a bug in the coordinator.
- [ ] A worker that fails to reply in time may simply be slow rather than failed, and the coordinator has no way to tell the difference.
- [ ] Trick question: Both are treated in exactly the same way.

### Question 14

Five workers have registered with the coordinator, and two of them are currently down. How many replies must the coordinator receive in a round to meet its quorum requirement and train a new model?

- [ ] 2
- [ ] 3
- [ ] 4
- [ ] 5

### Question 15

What happens when the coordinator receives fewer replies than the quorum in round 4?

- [ ] The coordinator exits with an error.
- [ ] The coordinator repeats round 4 until enough replies are received.
- [ ] The coordinator averages together whatever replies it did receive.
- [ ] The model is left unchanged and training continues with round 5.

### Question 16

Worker 2 is marked as down during round 3. Both shards it holds are also held by other live workers. In which round are those shards first trained on by a different worker?

- [ ] Round 3, since the coordinator immediately resends the request to another worker
- [ ] Round 4, when `choose_owners()` is next called
- [ ] Whichever round worker 2 next replies to a `Ping` request
- [ ] Never. The shards are unavailable for the rest of training.

### Question 17

What does it mean for a shard to be unavailable in a round?

- [ ] The shard's file is missing from the `test_cases/resources` directory.
- [ ] The worker assigned to the shard timed out in the previous round.
- [ ] More than one live worker holds the shard.
- [ ] No live worker holds the shard.

### Question 18

In Part 2, why must a worker's `Train()` method hold a lock while it trains?

- [ ] The gRPC server would otherwise crash.
- [ ] `fl_model.train()` modifies the list of weights it is given.
- [ ] The worker's gRPC server uses several threads, so a new `Train` request could otherwise begin training while a slow, earlier request is still training.
- [ ] To prevent the coordinator from sending requests to two workers at once

### Question 19

After training completes, a worker finds that `context.is_active()` returns `False`. In this project, what does this likely indicate?

- [ ] The worker has been shut down.
- [ ] The coordinator has crashed.
- [ ] Training failed and should be attempted again.
- [ ] The request's deadline has passed, so the coordinator is no longer waiting for a reply.

### Question 20

How does the coordinator find out that a worker it marked as down is reachable again?

- [ ] The worker calls `Register` again.
- [ ] The coordinator sends a `Ping` request to each down worker at the start of every round.
- [ ] The coordinator sends a `Train` request to every worker in every round, whether live or not.
- [ ] It never does. A worker that is marked as down is never used again.
