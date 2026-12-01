# CSCI 4061 -- Project 4: Federated Learning

> Archived from the Canvas assignment page
> <https://canvas.umn.edu/courses/579183/assignments/5763811>
>
> | | |
> |---|---|
> | **Due** | Fri Dec 11, 2026 11:59pm |
> | **Points** | 100 |
> | **Available** | Nov 23, 2026 12:00am - Dec 11, 2026 11:59pm |

---

**Due Dates**

- [Project Quiz](https://canvas.umn.edu/courses/579183/quizzes/1258906): December 2, 2026 (Canvas)
- Final Submission: December 11, 2026 (Gradescope)

6.25% of Course Grade

Projects are to be completed **individually or with a partner. Collaboration outside of your project team is prohibited.** See our [syllabus](https://canvas.umn.edu/courses/579183/assignments/syllabus) for full academic integrity policies.

**Starter Code:** [proj4-code.zip](https://csci4061-fa26.s3.amazonaws.com/proj4-code.zip)

Download and unpack the starter code linked above. Place the unpacked `proj4-code` *inside* of your existing `csci4061-fa26` directory to ensure you can access the project within your Docker environment.

## Introduction

Many of today's most important systems run on multiple, independent machines: they are *distributed systems* made up of many processes on many machines that cooperate by exchanging messages over a network. Building these systems is difficult because any of the machines involved, or the network between them, may fail or slow down at any time, and the rest of the system is expected to carry on regardless.

In this project, you will build a small distributed system for *federated learning*. In federated learning, a group of participants cooperates to train a single machine learning model without ever sharing their data with one another. This is how, for example, a phone keyboard can learn to predict the next word you will type from the typing habits of millions of users, without anyone's messages ever leaving their phone.

**You do not need any machine learning background for this project, and you will not write any machine learning code.** We provide a small, complete model for recognizing handwritten digits. Your job is to build the infrastructure around it: a *coordinator* process and a set of *worker* processes that communicate using gRPC, as we have studied in class.

In Part 1 of the project, you will build a federated learning system that works when nothing goes wrong. Workers will register themselves with the coordinator and report which pieces of the training data they hold. The coordinator will then decide which worker should train on which data, ask all of the workers to train in parallel, and combine their results.

In Part 2 of the project, you will make your system *fault tolerant*. Workers may become unreachable or respond too slowly. Your coordinator will detect these failures, carry on training with the workers that remain, shift work to other workers holding copies of the same data, and re-integrate failed workers back into the system when they recover.

This project will focus on a few important systems programming topics:

- Implementing gRPC servers and clients in Python
- Issuing several remote procedure calls concurrently
- Synchronizing threads within a gRPC server
- Data partitioning and replication
- Failure detection using deadlines and status codes
- Tolerating failed and slow processes

Each part of the project is divided into a sequence of small tasks. **Complete the tasks in order.** Every task comes with at least one test that you can pass as soon as you have completed that task, so you will always know whether you are ready to move on.

## Grading Criteria

- **Project Quiz (10%):** We have posted [a quiz](https://canvas.umn.edu/courses/579183/quizzes/1258906) about this assignment description on our class Canvas site. Complete the quiz by the due date. The quiz is to be completed **individually** but multiple attempts are allowed.
- **Automated Testing (45%):** We have provided automated tests along with instructions on how to run these tests from the command line. To pass the tests, you will need to ensure that your code runs according to the specifications given. Note that we have some additional tests we will run against your code that are not provided to you. These additional tests use different numbers of workers, different arrangements of data, and different failures than the provided tests.
- **Oral Exam (45%):** Shortly after the project due date, you will sign up for a brief oral exam with the TAs, who will ask you questions about your submitted code and the extent to which you understand your work. Oral exams will be done individually, not together with your project partner if you choose to work with one.

## Makefile

The Makefile provided as part of this project supports the following commands:

- `make`: Generate Python gRPC code from `federated.proto`. You must run this before running your code for the first time.
- `make clean`: Remove all generated code
- `make clean-tests`: Remove all files produced during the execution of the tests
- `make test`: Run all test cases
- `make test testnum=5`: Run test case \#5 only
- `make zip`: Create a zip file for submission to Gradescope

## Starter Code

| **File**           | **Purpose** | **Notes**                                                                       |
|--------------------|-------------|---------------------------------------------------------------------------------|
| `Makefile`         | Build       | Build file to generate gRPC code and test your code                             |
| `coordinator.py`   | *EDIT*      | The coordinator program                                                         |
| `worker_impl.py`   | *EDIT*      | Implementation of a worker                                                      |
| `worker.py`        | Provided    | The worker program. Parses arguments, then calls your code in `worker_impl.py`. |
| `federated.proto`  | Provided    | Definitions of all gRPC services and messages                                   |
| `fl_model.py`      | Provided    | Machine learning model: training, evaluation, and averaging                     |
| `fl_data.py`       | Provided    | Functions to load training and test data                                        |
| `faults.py`        | Provided    | Fault injection for workers, used in Part 2                                     |
| `test_cases/`      | Testing     | Test cases and related materials                                                |
| `worker_driver.py` | Testing     | Run a worker individually for tests                                             |
| `owners_check.py`  | Testing     | Tests coordinator shard assignments                                             |

Starter Code Files

**Note that you are only allowed to change the files marked as *EDIT* above.** For all other files, the autograder will ignore any modifications you make and use the standard version provided with the starter code.

## System Overview

### Federated Learning

A machine learning *model* is a function with many adjustable numeric parameters, called *weights*. *Training* a model means incrementally adjusting its weights so that the model does a better job on a set of example inputs. Our model looks at a small image of a handwritten digit and predicts which digit, 0 through 9, it shows. In this project, a model is nothing more than a Python list of 650 floats.

In federated learning, the training data is divided among many *workers*, and no worker's data is ever sent anywhere else. This design can offer benefits for scalability, fault tolerance, and data privacy. Each worker participates in *rounds* of training organized by a *coordinator*.

In each round:

1.  The coordinator sends the current model to the workers.
2.  Each worker trains the model on its own local data, producing a slightly different, slightly improved model.
3.  Each worker sends its new model back to the coordinator.
4.  The coordinator averages the workers' models together to produce the model for the next round.

No single worker has enough data to train a good model. In fact, we have arranged the data so that each worker has seen mostly just a few of the ten digits. Only by combining every worker's efforts does a good model emerge.

### Shards and Replication

The training data for this project is divided into eight *shards*, numbered 0 through 7. Each shard is a file of 100 images in the `test_cases/resources` directory. Each worker *holds* some of the shards, specified on the command line when it is started. While all of the data is stored in one place for convenience in this project, in reality the data may truly be partitioned and distributed across several locations.

Every shard is held by more than one worker. This *replication* is what will allow your system to tolerate failures in Part 2: if one worker holding a shard becomes unreachable, another worker holding the same shard can train on it instead. It also creates a problem to solve. To train properly, **each shard must be trained on by exactly one worker in each round**. It is the coordinator's job to decide which worker is responsible for training on which data shard, even in the presence of failures.

The coordinator does not know ahead of time which worker holds which shard. It learns this when each worker starts up and *registers* itself.

### Programs

Your system consists of two programs. The coordinator is started as follows:

``` console
> python3 coordinator.py <port> <num_workers> <num_rounds>
```

- `port`: The port on which the coordinator's gRPC server should listen
- `num_workers`: The number of workers the coordinator should wait for before it begins training
- `num_rounds`: The number of rounds of training to run

Each worker is started as follows:

``` console
> python3 worker.py <worker_id> <port> <coordinator_port> --shards <shard_ids>
```

- `worker_id`: A unique integer identifying this worker
- `port`: The port on which this worker's gRPC server should listen
- `coordinator_port`: The port on which the coordinator's gRPC server is listening
- `shard_ids`: A comma-separated list of the IDs of the shards this worker holds, e.g., `0,1,4,5`

`worker.py` is provided for you. It parses these arguments and then calls the `run_worker()` function that you will write in `worker_impl.py`.

For example, you could run a system with two workers by running each of the following commands in a different terminal:

``` console
> python3 coordinator.py 5000 2 5
> python3 worker.py 1 5001 5000 --shards 0,1,2,3
> python3 worker.py 2 5002 5000 --shards 0,1,2,3
```

All processes run on the same machine and contact each other at `localhost`. Again, this is a simplification for this project, but on a real distributed system the coordinator and each of the workers would run on a distinct host machine.

### Remote Procedure Calls

All communication uses the gRPC services defined in `federated.proto`. **Read this file carefully before you begin.** Notice that *both* programs act as gRPC servers:

- The coordinator implements the `Coordinator` service, which has a single remote procedure, `Register`. Each worker calls `Register` once, when it starts.
- Each worker implements the `Worker` service, which has three remote procedures called by the coordinator: `Train`, `Ping`, and `Shutdown`.

Running `make` generates the files `federated_pb2.py` and `federated_pb2_grpc.py` from this file.

### Provided Machine Learning Code

You will use the following functions. See the comments in `fl_model.py` and `fl_data.py` for full details.

- `fl_model.init_weights()`: Returns the initial model
- `fl_model.train(weights, samples)`: Trains a model on a list of samples and returns the new model
- `fl_model.evaluate(weights, samples)`: Returns a tuple `(accuracy, loss)` describing how well a model performs on a list of samples. Higher accuracy and lower loss are better.
- `fl_model.federated_average(updates)`: Combines the models returned by several workers into one model
- `fl_data.load_shards(shard_ids)`: Returns a list of all the samples in the given shards
- `fl_data.load_test_set()`: Returns a list of samples used to evaluate a model

A model can be placed directly into a `repeated double` field of a protobuf message. To get a regular Python list back out of such a field, use `list()`, e.g., `list(request.weights)`.

### Output

Our tests check the exact output of your coordinator and workers. Each task below tells you precisely what to print and when. **Do not print anything else** in your final submission. You will lose credit on the automated tests for any additional or missing output.

## Part 1: Federated Learning

In this part of the project, you may assume that every worker is reachable and responds promptly.

### Task 1: Worker Startup and Shutdown

Begin in `worker_impl.py` by giving a worker the ability to start up, answer simple requests, and shut down.

Complete the `run_worker()` function so that it does the following:

1.  Creates a gRPC server with a thread pool of `SERVER_THREADS` threads. You are given a list of *interceptors* that **you must pass along** when creating the server, like so:

        server = grpc.server(thread_pool, interceptors=interceptors)

    An interceptor is code that a gRPC server runs on each incoming request before the request reaches your servicer. We use one for the fault tolerance tests in Part 2. You don't need to do anything else with the interceptor.

2.  Adds an instance of the `WorkerServicer` class to the server

3.  Starts the server listening at `localhost` on the worker's assigned port

4.  Prints `Worker <id> started`, where `<id>` is the worker's ID.

5.  Waits until a `Shutdown` request has been received, blocking the worker's main thread until that happens.

6.  Stops the server, allowing a *grace period* of 1 second for any requests that are still in progress, and waits until the server has fully stopped

7.  Prints `Worker <id> shutting down`, where `<id>` is the ID of the worker.

Then, complete two of the methods of the `WorkerServicer` class:

- `Ping()` prints `Round <round>: Ping received`, using the round number in the request, and returns an empty `PingReply` instance.
- `Shutdown()` causes `run_worker()` to unblock in step 5 above and returns an empty reply.

#### Hints

- Feel free to add a new field to the `WorkerServicer` class to help with your thread synchronization.
- The `Shutdown()` method runs in one of the gRPC server's threads, while `run_worker()` runs in the program's main thread. You need a way for one thread to wait until another thread tells it to proceed. There are several ways you can do this, but Python's [`threading.Event`](https://docs.python.org/3/library/threading.html#event-objects) is arguably the most appropriate.
- Do not try to stop the server from inside of `Shutdown()`. The server needs to stay running until `Shutdown()` sends its response back to the coordinator and returns.
- [`server.stop()`](https://grpc.github.io/grpc/python/grpc.html#grpc.Server.stop) returns a `threading.Event` that you can use to block until the server has actually stopped, which may happen *after* this method returns.

#### Testing

We have provided a program that stands in for the coordinator so that you can test your worker by itself. Start a worker first in one terminal:

``` console
> python3 worker.py 1 5001 5000 --shards 0,1
Worker 1 started
```

Then run the test program in a second terminal:

``` console
> python3 worker_driver.py 5000 5001 lifecycle
Ping for round 1 succeeded
Ping for round 2 succeeded
Shutdown succeeded
```

Your worker should print the following and then exit:

``` text
Worker 1 started
Round 1: Ping received
Round 2: Ping received
Worker 1 shutting down
```

When this works, you should pass test 1.

### Task 2: Worker Training

Complete the `Train()` method of the `WorkerServicer` class. This method should:

1.  Check that the worker holds every shard named in the request. If it does not, the worker cannot do what is being asked. Abort the request with the status code `INVALID_ARGUMENT`:

        context.abort(grpc.StatusCode.INVALID_ARGUMENT, "Explanation of the problem")

    `context.abort()` raises an exception, so no code after it will run.

2.  Load the samples in the requested shards (use `fl_data.load_shards()`)

3.  Print `Round <round>: Training on shards <shard_ids> (<n> samples)`, where `<shard_ids>` is a Python list of the requested shard IDs in ascending order and `<n>` is the number of samples loaded. For example:

        Round 1: Training on shards [0, 3] (200 samples)

4.  Train the model contained in the request on the samples (use `fl_model.train()`)

5.  Reply with the round number from the request, the newly trained model, and the number of samples used

#### Testing

Use the `train` mode of the test program. After already starting a worker exactly as described above for Task 1:

``` console
> python3 worker_driver.py 5000 5001 train
Train reply: round 1, 100 samples, 650 weights
Model after round 1: accuracy 0.2300, loss 3.045
Train reply: round 2, 200 samples, 650 weights
Model after round 2: accuracy 0.4633, loss 1.972
Train request for shard 7 failed with status INVALID_ARGUMENT
Shutdown succeeded
```

When this works correctly, you should pass test 2.

### Task 3: Worker Registration

A worker must announce itself to the coordinator. Complete the `register_with_coordinator()` function, which sends a `Register` request containing the worker's ID, the port of the worker's gRPC server, and the IDs of the shards the worker holds.

Then, call this function from `run_worker()`. **The worker must register after its own server has started.** Otherwise, the coordinator could try to contact a worker that is not yet ready to answer. The worker prints nothing when it registers.

The coordinator and workers may be started in any order, so the coordinator may not be running yet when a worker tries to register. By default, a remote procedure call fails immediately when the server cannot be reached. Pass `wait_for_ready=True` when calling `Register` to instead wait until the coordinator becomes available:

``` python
stub.Register(request, wait_for_ready=True)
```

If a worker starts before the coordinator, you may notice a delay of a second or so before it registers. This is normal. gRPC waits for a short period before it tries to connect again.

#### Testing

Use the `register` mode of `worker_driver.py`. With a worker already started, exactly as described for Task 1 and Task 2:

``` console
> python3 worker_driver.py 5000 5001 register
Register request: worker 1, correct port, shards [0, 1]
Shutdown succeeded
```

When this works, you should pass tests 1 through 3. Your worker is now complete for Part 1.

### Task 4: Coordinator Registration and Shutdown

It's now time to focus on `coordinator.py`. In this task, your coordinator will start up, wait for workers to register, and then shut everything down without doing any training.

The `WorkerInfo` class is provided to hold what the coordinator knows about one worker.

You will need to complete the following:

- `CoordinatorServicer.Register()`: Creates a channel and stub for contacting the newly registered worker and records a `WorkerInfo` object for it
- `CoordinatorServicer.wait_for_workers()`: Blocks until the expected number of workers have registered, then returns their `WorkerInfo` objects in ascending order by worker ID
- `shutdown_workers()`: Sends a `Shutdown` request to each worker and closes its channel
- The main block at the bottom of the file, following the `TODO` comments for Task 4

You will need to think carefully about some thread synchronization issues here. `Register()` is called by the gRPC server's threads, possibly several concurrently or in parallel, while `wait_for_workers()` is called by the main thread.

You will need to ensure modifications and accesses to the `workers` dictionary are thread-safe. Also, you **may not busy wait** in `wait_for_workers()`. Use Python's [`threading.Condition`](https://docs.python.org/3/library/threading.html#condition-objects) and its built-in lock to enforce thread safety and implement efficient waiting in the main thread.

#### Hints

- A Python condition variable comes with a built-in lock by default, and here that is acceptable since we don't need multiple condition variables to share a single lock instance as we did in Project 3.
- Use Python's `sorted` feature to ensure the `WorkerInfo` list is in the expected, ascending order.

#### Testing

Workers may register in any order, but your coordinator's output must always be the same. This is why it prints nothing about workers until all of them have registered. With four workers and zero rounds, your coordinator should print the following:

``` console
> python3 coordinator.py 5000 4 0
Coordinator started, waiting for 4 workers
Worker 1 registered with shards [0, 1, 2, 3]
Worker 2 registered with shards [2, 3, 4, 5]
Worker 3 registered with shards [4, 5, 6, 7]
Worker 4 registered with shards [0, 1, 6, 7]
Coordinator shutting down
```

Each worker should print that it started and that it is shutting down, and all five processes should exit. When this works, you should pass test 4.

### Task 5: Shard Assignment

Before each round, the coordinator must decide which worker will train on each shard of the data set. Complete the coordinator's `choose_owners()` function, which makes this decision.

`choose_owners()` takes two parameters:

- `holders`: A dictionary mapping each worker's ID to the list of IDs of the shards that the worker holds
- `live_ids`: A set of the IDs of the workers that are currently *live*. In Part 1, this is always every worker.

It returns a tuple of two items:

- `assignment`: A dictionary mapping each live worker's ID to the list of IDs of the shards it should train on in this round
- `unavailable`: A list of the IDs of shards that no live worker holds. In Part 1, this is always empty.

You must use the following algorithm, which tries to spread shards evenly:

> Consider each shard in ascending order of shard ID. Assign the shard to the worker that holds it and has been assigned the fewest shards so far. If several such workers are tied, choose the one with the lowest worker ID.

The set of shards to consider is every shard held by at least one worker. The `assignment` dictionary must have an entry for every live worker, even if that worker is assigned no shards, and its entries must be added in ascending order of worker ID so that it prints consistently.

For example, suppose four workers hold the following shards:

| Worker | Shards Held |
|--------|-------------|
| 1      | 0, 1, 2, 3  |
| 2      | 2, 3, 4, 5  |
| 3      | 4, 5, 6, 7  |
| 4      | 0, 1, 6, 7  |

Shard Distribution Example

Shard 0 is held by workers 1 and 4, neither of which has any shards yet, so it goes to worker 1. Shard 1 is also held by workers 1 and 4, but worker 4 now has fewer shards, so it goes to worker 4. Continuing in this way produces the assignment `{1: [0, 3], 2: [2, 5], 3: [4, 6], 4: [1, 7]}`.

This function does not involve any RPC communication, so you can test it with a standalone program we have provided. The expected output from this program, once you have correctly implemented the shard assignment algorithm, is:

``` console
> python3 owners_check.py part1
Two workers that each hold every shard
  Holders: {1: [0, 1, 2, 3], 2: [0, 1, 2, 3]}
  Live workers: [1, 2]
  Assignment: {1: [0, 2], 2: [1, 3]}
  Unavailable shards: []
Four workers, each shard held by two of them
  Holders: {1: [0, 1, 2, 3], 2: [2, 3, 4, 5], 3: [4, 5, 6, 7], 4: [0, 1, 6, 7]}
  Live workers: [1, 2, 3, 4]
  Assignment: {1: [0, 3], 2: [2, 5], 3: [4, 6], 4: [1, 7]}
  Unavailable shards: []
Three workers holding different numbers of shards
  Holders: {1: [0, 1, 2, 3, 4, 5], 2: [0, 1, 2, 6, 7], 3: [3, 4, 5, 6, 7]}
  Live workers: [1, 2, 3]
  Assignment: {1: [0, 2, 5], 2: [1, 6, 7], 3: [3, 4]}
  Unavailable shards: []
Worker IDs that do not start from 1
  Holders: {7: [0, 1, 2], 3: [1, 2, 3], 5: [0, 3]}
  Live workers: [3, 5, 7]
  Assignment: {3: [1, 3], 5: [0], 7: [2]}
  Unavailable shards: []
One worker's shards are all held by less busy workers
  Holders: {1: [0, 1], 2: [0, 1, 2, 3], 3: [2, 3]}
  Live workers: [1, 2, 3]
  Assignment: {1: [0], 2: [1, 3], 3: [2]}
  Unavailable shards: []
```

This output is checked by test 5.

### Task 6: Training Rounds

You are now ready to train a model. Complete the `run_round()` function and the corresponding portion of the main block in `coordinator.py` so that your coordinator runs the requested number of rounds, numbered starting from 1. The first round starts from the initial model returned by `fl_model.init_weights()`, and each later round starts from the model produced by the round before it.

In each round, the coordinator should:

1.  Call `choose_owners()` and print `Round <round>: Assignment <assignment>`
2.  Send a `Train` request to every worker that was assigned at least one shard. The request contains the round number, the current model, and the IDs of the shards assigned to that worker.
3.  Collect the workers' replies
4.  Combine the workers' models using `fl_model.federated_average()`
5.  Evaluate the new model on the test set and print `Round <round>: <n> updates, accuracy <accuracy>, loss <loss>`, where `<n>` is the number of replies received, the accuracy is printed with 4 digits after the decimal point, and the loss is printed with 3 digits after the decimal point

For example:

``` text
Round 1: Assignment {1: [0, 3], 2: [2, 5], 3: [4, 6], 4: [1, 7]}
Round 1: 4 updates, accuracy 0.7367, loss 1.140
Round 2: Assignment {1: [0, 3], 2: [2, 5], 3: [4, 6], 4: [1, 7]}
Round 2: 4 updates, accuracy 0.8033, loss 0.769
```

*Hint*: As an example, you can print the number `average` with 3 digits after decimal point like so in Python: `print(f"Average = {average:.3f}")`

#### Concurrent Requests

**All workers must train at the same time.** A coordinator that waits for one worker to finish training before contacting the next would take far longer than necessary, and in Part 2 would allow a single slow worker to hold up everyone else.

Traditionally, we have invoked remote procedures as follows, which does not return until the reply arrives:

``` python
reply = stub.Train(request)
```

Every remote procedure in a gRPC stub can also be called in a second way:

``` python
call = stub.Train.future(request)
```

This sends the request and **returns immediately**, without waiting for the reply. The object returned is called a *future*. It represents a result that is not available yet but will be at some point in the future. When you are ready for the reply, call the future's `result()` method, which waits until the reply has arrived and then returns it:

``` python
reply = call.result()
```

Your coordinator must first start a `Train` request to every worker, and only then begin waiting for results.

#### Consistent Results

Replies may arrive in any order, but your coordinator must always produce the same output. Always wait for and collect results in ascending order of worker ID. Note that waiting on the futures in this order costs nothing: all of the workers are training in the meantime regardless of which future you are waiting on.

#### Testing

You should now pass tests 1 through 8. You can also experiment by starting a coordinator and workers yourself. As the rounds go by, you should see the model's accuracy improve.

## Part 2: Fault Tolerance

In this part of the project, you will extend the same code you wrote in Part 1 so that training succeeds even when workers fail.

**Your Part 1 tests must continue to pass.** If no worker fails, the output of your programs should be exactly the same as it was in Part 1.

### Fault Injection

To reliably test fault tolerance, we need to induce reproducible, consistent failures in the worker nodes. The provided `worker.py` program accepts two additional command-line flags that script a worker's failures ahead of time:

- `--down <R1>-<R2>`: The worker is unreachable from round `R1` up to, but not including, round `R2`. During these rounds, every `Train` and `Ping` request to the worker fails with the status code `UNAVAILABLE`. This is the same status code a request fails with when the worker process has crashed or the network connection to it is broken. To make a worker unreachable forever, leave off the second round number, as in `--down 3-`.
- `--slow-at <R>`: In round `R`, the worker's call to `fl_model.train()` takes three seconds rather than a few milliseconds.

For example, this worker is unreachable in rounds 3, 4, and 5 and slow in round 8:

``` console
> python3 worker.py 2 5002 5000 --shards 2,3,4,5 --down 3-6 --slow-at 8
```

These flags are implemented by the interceptor you passed to `grpc.server()` in Part 1, which examines each request before your servicer sees it. The interceptor prints a line beginning with `FAULT:` each time it interferes with a request. There is nothing you need to add to your worker to make this work.

### Task 1: Deadlines and Failed Requests

Up to now, your coordinator has waited as long as necessary for each reply and has assumed that every request succeeds. Change `run_round()` so that:

- Each `Train` request has a *deadline*. Pass `timeout=TRAIN_TIMEOUT_SEC` when starting the request:

      call = stub.Train.future(request, timeout=TRAIN_TIMEOUT_SEC)

- Failed requests are handled. When a request fails, the future's `result()` method raises a `grpc.RpcError` exception. The exception's `code()` method returns a status code describing what went wrong.

How your coordinator responds depends on the status code:

- `grpc.StatusCode.DEADLINE_EXCEEDED`: No reply arrived before the deadline. The worker is slow, but may be perfectly healthy. Print `Round <round>: Worker <id> timed out`. The worker remains live and is used again as normal in the next round.
- Anything else: The worker is considered to have failed. Mark it as no longer live by setting the `is_live` field of its `WorkerInfo`, and print `Round <round>: Worker <id> is down`.

In either case, the round continues using the replies of the other workers. These messages must be printed in ascending order of worker ID, after the round's `Assignment` message and before its final message. For example:

``` text
Round 3: Assignment {1: [0, 3], 2: [2, 5], 3: [4, 6], 4: [1, 7]}
Round 3: Worker 3 timed out
Round 3: 3 updates, accuracy 0.7967, loss 0.681
```

Also change `shutdown_workers()` so that it sends a `Shutdown` request to *every* worker, whether live or not, with a timeout of `SHUTDOWN_TIMEOUT_SEC`, and ignores any errors.

You should now pass tests 9 and 10.

### Task 2: Quorum

Averaging together the models of too few workers produces a poor model, because it reflects too little of the data. Your coordinator will therefore require a *quorum* (minimum number) of replies in order to complete a round. The quorum is half of the total number of registered workers (whether live or not), rounded up, such as 2 for four workers and 3 for five workers.

If the number of replies received in a round is less than the quorum, the coordinator does not average or evaluate anything. Instead, it prints `Round <round>: Skipped, received <n> of the <quorum> updates required` in place of the round's final message, and the model is left unchanged. Training then continues with the next round number. For example:

``` text
Round 3: Assignment {1: [0, 3], 2: [2, 5], 3: [4, 6], 4: [1, 7]}
Round 3: Worker 1 timed out
Round 3: Worker 2 timed out
Round 3: Worker 4 timed out
Round 3: Skipped, received 1 of the 2 updates required
```

You should now pass test 11.

### Task 3: Failover

When a worker is down, the shards that would have been assigned to it should be trained on by other workers that hold them. Because `choose_owners()` is called at the start of every round, all that is needed is for it to take failures into account.

Extend `choose_owners()` so that:

- Only live workers are assigned shards, and only live workers have an entry in `assignment`
- Any shard that is not held by any live worker is added to `unavailable`, in ascending order by shard ID

Test this using the `owners_check.py` provided program. Here is output from a successful test run:

``` console
> python3 owners_check.py part2
One of four workers is down
  Holders: {1: [0, 1, 2, 3], 2: [2, 3, 4, 5], 3: [4, 5, 6, 7], 4: [0, 1, 6, 7]}
  Live workers: [1, 3, 4]
  Assignment: {1: [0, 2, 3], 3: [4, 5, 7], 4: [1, 6]}
  Unavailable shards: []
Both holders of shards 2 and 3 are down
  Holders: {1: [0, 1, 2, 3], 2: [2, 3, 4, 5], 3: [4, 5, 6, 7], 4: [0, 1, 6, 7]}
  Live workers: [3, 4]
  Assignment: {3: [4, 5, 6], 4: [0, 1, 7]}
  Unavailable shards: [2, 3]
Only one worker is live
  Holders: {1: [0, 1, 2, 3], 2: [2, 3, 4, 5], 3: [4, 5, 6, 7], 4: [0, 1, 6, 7]}
  Live workers: [2]
  Assignment: {2: [2, 3, 4, 5]}
  Unavailable shards: [0, 1, 6, 7]
A live worker holds no shards that it needs to train on
  Holders: {1: [0, 1], 2: [0, 1, 2, 3], 3: [2, 3], 4: [4]}
  Live workers: [1, 2, 3]
  Assignment: {1: [0], 2: [1, 3], 3: [2]}
  Unavailable shards: [4]
No workers are live
  Holders: {1: [0, 1], 2: [1, 2]}
  Live workers: []
  Assignment: {}
  Unavailable shards: [0, 1, 2]
```

Then, update `run_round()` to pass the IDs of the workers that are currently live to `choose_owners()` (use the `is_live` field of the `WorkerInfo` class). If any shards are unavailable, the round goes ahead without them, and the coordinator prints `Round <round>: Shards <shard_ids> are unavailable` immediately after the round's `Assignment` message. For example:

``` text
Round 4: Assignment {3: [4, 5, 6], 4: [0, 1, 7]}
Round 4: Shards [2, 3] are unavailable
Round 4: 2 updates, accuracy 0.8200, loss 0.628
```

Note that a worker that fails in the middle of a round is detected only when its request fails, so the shards assigned to it are missed for that one round. They are reassigned starting from the following round.

You should now pass tests 12 through 14.

### Task 4: Late Work

Return to `worker_impl.py`. Consider what happens to a slow worker. The coordinator gives up waiting for its reply and, soon after, begins the next round by sending the worker a new `Train` request. But the worker is still busy training for the previous round. Because a gRPC server handles requests using a pool of threads, the worker will begin training for the new round before training on the old round completed. There are two problems to fix.

First, a worker should train on behalf of only one request at a time. Otherwise, a struggling worker is given even more work to do. Add a lock to `WorkerServicer` and hold it in `Train()` while loading shards, printing the `Training on shards` message, and training. The lock must be acquired before the message is printed.

Second, the result of training for a request whose deadline has passed is useless: the coordinator is no longer waiting for it. After training completes, check whether the request is still active by calling `context.is_active()`. If this returns `False`, print `Round <round>: Deadline passed, discarding update` and return an empty `TrainReply`.

A worker that is slow in round 2 should print the following:

``` text
Round 1: Training on shards [4, 6] (200 samples)
Round 2: Training on shards [4, 6] (200 samples)
FAULT: Training is slow, will take 3.0 seconds
Round 2: Deadline passed, discarding update
Round 3: Training on shards [4, 6] (200 samples)
```

You should now pass test 15.

### Task 5: Rejoining

Finally, a worker that was down may become reachable again, and the coordinator should put it back to work. For this to happen, the coordinator must check on its failed workers.

Complete the `ping_down_workers()` function and call it at the start of every round, before `run_round()`. This function should:

1.  Send a `Ping` request containing the current round number to every worker that is not live, using a timeout of `PING_TIMEOUT_SEC`. As with training, start all of the requests before waiting for any of their results.
2.  Collect results in ascending order of worker ID. If a worker replies successfully, mark it as live again and print `Round <round>: Worker <id> is back up`. If the request fails for any reason, the worker is still down, and nothing is printed.

A worker that is live again is immediately eligible to be assigned shards by `choose_owners()` in the same round. For example:

``` text
Round 5: Assignment {1: [0, 2, 3], 3: [4, 5, 7], 4: [1, 6]}
Round 5: 3 updates, accuracy 0.8600, loss 0.472
Round 6: Worker 2 is back up
Round 6: Assignment {1: [0, 3], 2: [2, 5], 3: [4, 6], 4: [1, 7]}
Round 6: 4 updates, accuracy 0.8700, loss 0.444
```

You should now pass all of the provided tests.

## Testing Your Code

Run `make test` to run all of the provided tests, or use syntax like `make test testnum=5` to run a specific test. Most tests start a coordinator and several worker processes at once.

A few things to keep in mind:

- In some tests, the output of certain workers is not checked. This allows you to pass each task's tests before you have completed later tasks.
- If your coordinator or a worker fails to exit, the test waits 20 seconds before giving up. A full run of the tests will be slow until your processes shut down properly.
- Tests involving slow workers take a few seconds each, since a slow worker really does take 3 seconds to train.

### Tests and Ports

By default, the tests use ports `2000` through `2006`. This can lead to errors if some other process has bound to those ports. For example, a worker left running from an earlier experiment will interfere with later tests.

The `test` targets accept an optional `port_base` argument to change the range of port numbers used. For example, to use ports `5000` through `5006`:

``` console
> make test port_base=5000
```

## Submission

You must submit your code to Gradescope to receive credit for this project. Run the `make zip` command to create a zip archive suitable for uploading to Gradescope.

**Remember, you can only modify the files designated as *EDIT* in the table above.** The autograder replaces every other file with the standard version provided in the starter code.

**It is your responsibility to ensure that the Gradescope autograder results match your expectations based on local testing.**

You may also wish to review the late submission policy detailed in the [course syllabus](https://canvas.umn.edu/courses/579183/assignments/syllabus) to understand what score you will receive if submitting your work after the deadline. **No project submissions are accepted more than 48 hours after the deadline.**

### Intermittent Gradescope Test Failures

You may observe that submitting the same code to the autograder multiple times produces different results. There are two main reasons for this:

1.  Your code's output depends on timing. For example, you may be printing messages in the order that replies arrive rather than in order of worker ID, or your code may not be thread safe. Fix your code so that it *always* behaves correctly.
2.  Your code attempted to bind to a port that was already claimed by a different process on the autograder server. Unfortunately, Gradescope has set up its infrastructure such that your code is running on a shared machine with other code, which may try to bind to the same port. This is out of our control.

In light of these potential issues, you can regard your autograder-assigned score as provisional. After the project deadline, course staff will download all student submissions and run each submission **once**, making sure to use free ports. If you run into port reservation issues on the autograder, you don't need to worry about these affecting your final test results.

## Acknowledgments

The handwritten digit data used in this project is derived from the "Optical Recognition of Handwritten Digits" dataset by E. Alpaydin and C. Kaynak, available from the [UCI Machine Learning Repository](https://doi.org/10.24432/C50P49) under a CC BY 4.0 license.
