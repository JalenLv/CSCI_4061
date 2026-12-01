# Stands in for the coordinator to check that a worker trains on behalf of one
# request at a time (Part 2, Task 4). Start the worker with shards 0,1 and
# --slow-at 1, then:
#
#   python3 lock_driver.py <coordinator_port> <worker_port>
#
# Sends Train for round 1 (slow, 3 s), then 0.5 s later Train for round 2, both
# with a 10 s deadline. With the lock, round 2 waits for round 1 and finishes
# second. Without it, round 2 trains at once and finishes first. The worker's
# own output reads the same either way, so this order is the check.

import os
import queue
import sys
import threading
import time
from concurrent import futures

# Run from the project directory: import its modules, not this directory's
sys.path.insert(0, os.getcwd())

import federated_pb2
import federated_pb2_grpc
import fl_model
import grpc

TIMEOUT_SEC = 10


class FakeCoordinator(federated_pb2_grpc.CoordinatorServicer):
    def __init__(self) -> None:
        self.registrations: queue.Queue = queue.Queue()

    def Register(self, request, context):
        self.registrations.put(request)
        return federated_pb2.RegisterReply()


if __name__ == "__main__":
    coordinator_port, worker_port = int(sys.argv[1]), int(sys.argv[2])
    coordinator = FakeCoordinator()
    server = grpc.server(futures.ThreadPoolExecutor(max_workers=2))
    federated_pb2_grpc.add_CoordinatorServicer_to_server(coordinator, server)
    server.add_insecure_port(f"localhost:{coordinator_port}")
    server.start()

    try:
        coordinator.registrations.get(timeout=TIMEOUT_SEC)
    except queue.Empty:
        print(f"Worker did not register within {TIMEOUT_SEC} seconds")
        server.stop(grace=0)
        sys.exit(1)

    finished: list[int] = []
    finished_lock = threading.Lock()

    def record(round_num: int):
        def callback(_future) -> None:
            with finished_lock:
                finished.append(round_num)

        return callback

    with grpc.insecure_channel(f"localhost:{worker_port}") as channel:
        stub = federated_pb2_grpc.WorkerStub(channel)
        weights = fl_model.init_weights()
        calls = []
        for round_num, shard_ids in [(1, [0, 1]), (2, [0])]:
            request = federated_pb2.TrainRequest(
                round=round_num, weights=weights, shard_ids=shard_ids
            )
            call = stub.Train.future(request, timeout=TIMEOUT_SEC)
            call.add_done_callback(record(round_num))
            calls.append(call)
            time.sleep(0.5)

        for call in calls:
            try:
                reply = call.result()
                print(
                    f"Round {reply.round} reply: {reply.num_samples} samples, "
                    f"{len(reply.weights)} weights"
                )
            except grpc.RpcError as e:
                print(f"Train request failed with status {e.code().name}")
        with finished_lock:
            order = ", ".join(f"round {r}" for r in finished)
        print(f"Replies finished in this order: {order}")

        try:
            stub.Shutdown(federated_pb2.ShutdownRequest(), timeout=TIMEOUT_SEC)
            print("Shutdown succeeded")
        except grpc.RpcError as e:
            print(f"Shutdown failed with status {e.code().name}")

    server.stop(grace=1).wait()
