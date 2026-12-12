# Lesson 3: a gRPC server
# Run: make && python3 02_server.py [port]      (Ctrl-C to stop)
import sys
import threading
import time
from concurrent import futures

import grpc
import toy_pb2
import toy_pb2_grpc

DEFAULT_PORT = 50061


# The generated base class has one method per rpc in toy.proto. Override them.
class CalcServicer(toy_pb2_grpc.CalcServicer):
    def Square(
        self, request: toy_pb2.SquareRequest, context: grpc.ServicerContext
    ) -> toy_pb2.SquareReply:
        # Each request runs on one of the server's pool threads
        me = threading.current_thread().name
        print(f"[{me}] job {request.job_id}: started")

        if len(request.numbers) == 0:
            # abort() raises an exception: the client's call fails with this status,
            # and nothing after this line runs
            context.abort(grpc.StatusCode.INVALID_ARGUMENT, "no numbers to square")

        time.sleep(request.delay_sec)  # pretend to work

        # Has the client hung up (for example, its deadline passed)?
        if not context.is_active():
            print(f"[{me}] job {request.job_id}: client is gone, dropping the result")
            return toy_pb2.SquareReply()

        print(f"[{me}] job {request.job_id}: done")
        return toy_pb2.SquareReply(
            job_id=request.job_id, squares=[x * x for x in request.numbers]
        )


if __name__ == "__main__":
    port = int(sys.argv[1]) if len(sys.argv) > 1 else DEFAULT_PORT

    # The server's pool runs servicer methods, like proj3's worker threads
    server = grpc.server(futures.ThreadPoolExecutor(max_workers=4))
    toy_pb2_grpc.add_CalcServicer_to_server(CalcServicer(), server)
    server.add_insecure_port(f"localhost:{port}")
    server.start()  # returns right away: the pool threads do the serving from now on
    print(f"Calc server listening on port {port}, Ctrl-C to stop")

    try:
        server.wait_for_termination()  # main thread just blocks here
    except KeyboardInterrupt:
        pass
    # stop(grace) refuses new requests, gives running ones 'grace' seconds to finish,
    # and returns an Event that is set once the server has fully stopped
    server.stop(1).wait()
    print("Calc server stopped")
