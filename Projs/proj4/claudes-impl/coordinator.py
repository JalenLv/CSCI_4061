# SPDX-FileCopyrightText: 2026 John Kolb <jhkolb@umn.edu>
# SPDX-License-Identifier: GPL-3.0-or-later
import dataclasses
import math
import sys
import threading
from concurrent import futures

import federated_pb2
import federated_pb2_grpc
import fl_data
import fl_model
import grpc

# Number of threads in the coordinator's gRPC server thread pool
SERVER_THREADS = 4
# Maximum time to wait for a worker to reply to a Train request, in seconds
TRAIN_TIMEOUT_SEC = 2.0
# Maximum time to wait for a worker to reply to a Ping request, in seconds
PING_TIMEOUT_SEC = 1.0
# Maximum time to wait for a worker to reply to a Shutdown request, in seconds
SHUTDOWN_TIMEOUT_SEC = 1.0


# Everything the coordinator knows about one worker
@dataclasses.dataclass
class WorkerInfo:
    worker_id: int
    # IDs of the data shards this worker holds, in ascending order
    shard_ids: list[int]
    # Used to send requests to this worker
    channel: grpc.Channel
    stub: federated_pb2_grpc.WorkerStub
    # False if we believe this worker has failed (used in Part 2 only)
    is_live: bool = True


class CoordinatorServicer(federated_pb2_grpc.CoordinatorServicer):
    def __init__(self) -> None:
        # Maps worker ID to WorkerInfo for each registered worker
        self.workers: dict[int, WorkerInfo] = {}
        # Its lock protects 'self.workers'; Register() notifies it and
        # wait_for_workers() waits on it
        self.registered = threading.Condition()

    # Record the existence of a new worker
    def Register(
        self, request: federated_pb2.RegisterRequest, context: grpc.ServicerContext
    ) -> federated_pb2.RegisterReply:
        channel = grpc.insecure_channel(f"localhost:{request.port}")
        info = WorkerInfo(
            worker_id=request.worker_id,
            shard_ids=sorted(request.shard_ids),
            channel=channel,
            stub=federated_pb2_grpc.WorkerStub(channel),
        )
        with self.registered:
            self.workers[request.worker_id] = info
            self.registered.notify_all()
        return federated_pb2.RegisterReply()

    # Block until at least 'num_workers' workers have registered
    # Returns a list of WorkerInfo objects in ascending order of worker ID
    def wait_for_workers(self, num_workers: int) -> list[WorkerInfo]:
        with self.registered:
            # wait_for() rechecks the condition each time it wakes, and sleeps
            # with the lock released in between
            self.registered.wait_for(lambda: len(self.workers) >= num_workers)
            return sorted(self.workers.values(), key=lambda info: info.worker_id)


# Decide which worker will train on each data shard in one round
# holders: Maps each worker's ID to the list of shard IDs that worker holds
# live_ids: IDs of the workers that are currently live
# Returns a tuple (assignment, unavailable)
#   assignment: Maps the ID of each live worker to the list of shard IDs it
#       should train on (possibly empty), in ascending order
#   unavailable: List of the IDs of shards with no live holder, in ascending
#       order
def choose_owners(
    holders: dict[int, list[int]], live_ids: set[int]
) -> tuple[dict[int, list[int]], list[int]]:
    # One entry per live worker, added in ascending order of worker ID
    assignment: dict[int, list[int]] = {
        worker_id: [] for worker_id in sorted(holders) if worker_id in live_ids
    }
    unavailable: list[int] = []
    all_shards = sorted({shard for held in holders.values() for shard in held})
    for shard in all_shards:
        live_holders = [w for w in assignment if shard in holders[w]]
        if not live_holders:
            unavailable.append(shard)
            continue
        # Fewest shards so far, then lowest ID
        owner = min(live_holders, key=lambda w: (len(assignment[w]), w))
        assignment[owner].append(shard)
    return assignment, unavailable


# Check if any workers believed to have failed are reachable again
# round_num: The current round of training
# workers: All registered workers, in ascending order of worker ID
def ping_down_workers(round_num: int, workers: list[WorkerInfo]) -> None:
    request = federated_pb2.PingRequest(round=round_num)
    calls = [
        (info, info.stub.Ping.future(request, timeout=PING_TIMEOUT_SEC))
        for info in workers
        if not info.is_live
    ]
    for info, call in calls:
        try:
            call.result()
        except grpc.RpcError:
            continue  # Still down
        info.is_live = True
        print(f"Round {round_num}: Worker {info.worker_id} is back up")


# Run one round of federated learning
# round_num: The current round of training
# workers: All registered workers, in ascending order of worker ID
# weights: The current model
# test_set: Samples used to evaluate the new model
# Returns the model to use in the next round
def run_round(
    round_num: int,
    workers: list[WorkerInfo],
    weights: list[float],
    test_set: list[fl_data.Sample],
) -> list[float]:
    holders = {info.worker_id: info.shard_ids for info in workers}
    live_ids = {info.worker_id for info in workers if info.is_live}
    assignment, unavailable = choose_owners(holders, live_ids)
    print(f"Round {round_num}: Assignment {assignment}")
    if unavailable:
        print(f"Round {round_num}: Shards {unavailable} are unavailable")

    # Start every request before waiting for any reply, so all workers train at
    # the same time
    calls = []
    for info in workers:
        shard_ids = assignment.get(info.worker_id, [])
        if not shard_ids:
            continue
        request = federated_pb2.TrainRequest(
            round=round_num, weights=weights, shard_ids=shard_ids
        )
        calls.append((info, info.stub.Train.future(request, timeout=TRAIN_TIMEOUT_SEC)))

    # Collect in ascending order of worker ID, whatever order replies arrive in
    updates: dict[int, tuple[list[float], int]] = {}
    for info, call in calls:
        try:
            reply = call.result()
        except grpc.RpcError as e:
            if e.code() == grpc.StatusCode.DEADLINE_EXCEEDED:
                # Slow, not necessarily failed: stays live
                print(f"Round {round_num}: Worker {info.worker_id} timed out")
            else:
                info.is_live = False
                print(f"Round {round_num}: Worker {info.worker_id} is down")
            continue
        updates[info.worker_id] = (list(reply.weights), reply.num_samples)

    # Half of all registered workers, live or not, rounded up. At least 1, so a
    # coordinator with no workers skips rounds instead of averaging nothing.
    quorum = max(1, math.ceil(len(workers) / 2))
    if len(updates) < quorum:
        print(
            f"Round {round_num}: Skipped, received {len(updates)} of the {quorum} "
            "updates required"
        )
        return weights

    new_weights = fl_model.federated_average(updates)
    accuracy, loss = fl_model.evaluate(new_weights, test_set)
    print(
        f"Round {round_num}: {len(updates)} updates, accuracy {accuracy:.4f}, "
        f"loss {loss:.3f}"
    )
    return new_weights


# Tell every worker to exit
# workers: All registered workers, in ascending order of worker ID
def shutdown_workers(workers: list[WorkerInfo]) -> None:
    # Down workers too: the worker process may well still be running
    for info in workers:
        try:
            info.stub.Shutdown(
                federated_pb2.ShutdownRequest(), timeout=SHUTDOWN_TIMEOUT_SEC
            )
        except grpc.RpcError:
            pass
        info.channel.close()


if __name__ == "__main__":
    if len(sys.argv) != 4:
        print(f"Usage: python3 {sys.argv[0]} <port> <num_workers> <num_rounds>")
        sys.exit(1)
    port = int(sys.argv[1])
    num_workers = int(sys.argv[2])
    num_rounds = int(sys.argv[3])

    servicer = CoordinatorServicer()
    server = grpc.server(futures.ThreadPoolExecutor(max_workers=SERVER_THREADS))
    federated_pb2_grpc.add_CoordinatorServicer_to_server(servicer, server)
    server.add_insecure_port(f"localhost:{port}")
    server.start()
    print(f"Coordinator started, waiting for {num_workers} workers")

    workers = servicer.wait_for_workers(num_workers)
    for info in workers:
        print(f"Worker {info.worker_id} registered with shards {info.shard_ids}")

    weights = fl_model.init_weights()
    test_set = fl_data.load_test_set()
    for round_num in range(1, num_rounds + 1):
        ping_down_workers(round_num, workers)
        weights = run_round(round_num, workers, weights, test_set)

    shutdown_workers(workers)
    server.stop(grace=1).wait()
    print("Coordinator shutting down")
