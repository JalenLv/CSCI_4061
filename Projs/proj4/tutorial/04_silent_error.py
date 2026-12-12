# Lesson 4b: an exception inside a servicer method is silent
# Run: make && python3 04_silent_error.py
#      python3 04_silent_error.py debug     (turns on gRPC's error log)
import logging
import sys
from concurrent import futures

import grpc
import toy_pb2
import toy_pb2_grpc

PORT = 50071


class BuggyCalc(toy_pb2_grpc.CalcServicer):
    def Square(
        self, request: toy_pb2.SquareRequest, context: grpc.ServicerContext
    ) -> toy_pb2.SquareReply:
        scale = 1 / request.job_id  # a bug: job_id 0 raises ZeroDivisionError
        return toy_pb2.SquareReply(job_id=request.job_id)


if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] == "debug":
        logging.basicConfig()  # print log messages, including gRPC's, to stderr

    # This one process is both the server and the client
    server = grpc.server(futures.ThreadPoolExecutor(max_workers=4))
    toy_pb2_grpc.add_CalcServicer_to_server(BuggyCalc(), server)
    server.add_insecure_port(f"localhost:{PORT}")
    server.start()

    with grpc.insecure_channel(f"localhost:{PORT}") as channel:
        stub = toy_pb2_grpc.CalcStub(channel)
        for job in [0, 5]:
            try:
                reply = stub.Square(toy_pb2.SquareRequest(job_id=job))
                print(f"client: job {job} worked")
            except grpc.RpcError as e:
                print(f"client: job {job} failed with {e.code().name}: {e.details()}")

    server.stop(0).wait()
    print("server is still fine, and stopped normally")
