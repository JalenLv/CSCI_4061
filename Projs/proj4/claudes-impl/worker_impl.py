# SPDX-FileCopyrightText: 2026 John Kolb <jhkolb@umn.edu>
# SPDX-License-Identifier: GPL-3.0-or-later
import threading
from concurrent import futures

import federated_pb2
import federated_pb2_grpc
import fl_data
import fl_model
import grpc

# Number of threads in the worker's gRPC server thread pool
SERVER_THREADS = 4


class WorkerServicer(federated_pb2_grpc.WorkerServicer):
    # worker_id: This worker's unique ID
    # shard_ids: IDs of the data shards this worker holds
    def __init__(self, worker_id: int, shard_ids: list[int]) -> None:
        self.worker_id = worker_id
        self.shard_ids = shard_ids
        # Set by Shutdown(), waited on by run_worker()
        self.shutdown_requested = threading.Event()
        # Held while loading shards and training, so one request trains at a time
        self.train_lock = threading.Lock()

    # Train the model on the requested data shards
    def Train(
        self, request: federated_pb2.TrainRequest, context: grpc.ServicerContext
    ) -> federated_pb2.TrainReply:
        shard_ids = sorted(request.shard_ids)
        missing = [shard_id for shard_id in shard_ids if shard_id not in self.shard_ids]
        if missing:
            # Raises an exception, so nothing below this line runs
            context.abort(
                grpc.StatusCode.INVALID_ARGUMENT,
                f"Worker {self.worker_id} does not hold shards {missing}",
            )

        # The deadline check stays inside the lock too, so the "Deadline passed"
        # line prints before the next request's "Training on shards" line
        with self.train_lock:
            samples = fl_data.load_shards(shard_ids)
            print(
                f"Round {request.round}: Training on shards {shard_ids} "
                f"({len(samples)} samples)"
            )
            new_weights = fl_model.train(list(request.weights), samples)
            if not context.is_active():
                print(f"Round {request.round}: Deadline passed, discarding update")
                return federated_pb2.TrainReply()

        return federated_pb2.TrainReply(
            round=request.round, weights=new_weights, num_samples=len(samples)
        )

    # Let the coordinator know we are reachable
    def Ping(
        self, request: federated_pb2.PingRequest, context: grpc.ServicerContext
    ) -> federated_pb2.PingReply:
        print(f"Round {request.round}: Ping received")
        return federated_pb2.PingReply()

    # Begin shutting down this worker
    def Shutdown(
        self, request: federated_pb2.ShutdownRequest, context: grpc.ServicerContext
    ) -> federated_pb2.ShutdownReply:
        # Stopping the server here would cancel this very call before its reply
        # goes out, so only wake run_worker(), which stops the server
        self.shutdown_requested.set()
        return federated_pb2.ShutdownReply()


# Announce this worker to the coordinator
# worker_id: This worker's unique ID
# port: Port on which this worker's gRPC server is listening
# coordinator_port: Port on which the coordinator's gRPC server is listening
# shard_ids: IDs of the data shards this worker holds
def register_with_coordinator(
    worker_id: int, port: int, coordinator_port: int, shard_ids: list[int]
) -> None:
    request = federated_pb2.RegisterRequest(
        worker_id=worker_id, port=port, shard_ids=shard_ids
    )
    with grpc.insecure_channel(f"localhost:{coordinator_port}") as channel:
        stub = federated_pb2_grpc.CoordinatorStub(channel)
        # Without wait_for_ready, the call fails at once with UNAVAILABLE if the
        # coordinator isn't listening yet
        stub.Register(request, wait_for_ready=True)


# Run a worker until the coordinator tells it to shut down
# worker_id: This worker's unique ID
# port: Port on which this worker's gRPC server should listen
# coordinator_port: Port on which the coordinator's gRPC server is listening
# shard_ids: IDs of the data shards this worker holds
# interceptors: Interceptors to install in this worker's gRPC server
def run_worker(
    worker_id: int,
    port: int,
    coordinator_port: int,
    shard_ids: list[int],
    interceptors: list[grpc.ServerInterceptor],
) -> None:
    servicer = WorkerServicer(worker_id, shard_ids)
    server = grpc.server(
        futures.ThreadPoolExecutor(max_workers=SERVER_THREADS),
        interceptors=interceptors,
    )
    federated_pb2_grpc.add_WorkerServicer_to_server(servicer, server)
    server.add_insecure_port(f"localhost:{port}")
    server.start()
    print(f"Worker {worker_id} started")

    # Only now that the server is answering may the coordinator learn about us
    register_with_coordinator(worker_id, port, coordinator_port, shard_ids)

    servicer.shutdown_requested.wait()
    server.stop(grace=1).wait()
    print(f"Worker {worker_id} shutting down")
