# Lesson 4a: Python waits for running threads before the process exits
# Run: make && time python3 03_exit_waits.py thread
#      time python3 03_exit_waits.py grpc
import sys
import threading
import time
from concurrent import futures

import grpc
import toy_pb2
import toy_pb2_grpc

PORT = 50070
START = time.time()


def log(message: str) -> None:
    print(f"[{time.time() - START:.1f}s] {message}")


def sleeper() -> None:
    time.sleep(3)
    log("thread: done sleeping")


class SlowCalc(toy_pb2_grpc.CalcServicer):
    def Square(
        self, request: toy_pb2.SquareRequest, context: grpc.ServicerContext
    ) -> toy_pb2.SquareReply:
        time.sleep(request.delay_sec)
        log("server: handler done sleeping")
        return toy_pb2.SquareReply()


if __name__ == "__main__":
    mode = sys.argv[1] if len(sys.argv) > 1 else "thread"

    if mode == "thread":
        # A plain thread. In C, returning from main would kill it.
        threading.Thread(target=sleeper).start()

    else:
        # This one process is both the server and the client
        server = grpc.server(futures.ThreadPoolExecutor(max_workers=4))
        toy_pb2_grpc.add_CalcServicer_to_server(SlowCalc(), server)
        server.add_insecure_port(f"localhost:{PORT}")
        server.start()

        with grpc.insecure_channel(f"localhost:{PORT}") as channel:
            stub = toy_pb2_grpc.CalcStub(channel)
            try:
                # The handler sleeps 3 s, but we only wait 0.5 s
                stub.Square(toy_pb2.SquareRequest(delay_sec=3), timeout=0.5)
            except grpc.RpcError as e:
                log(f"client: {e.code().name}")

        server.stop(1).wait()  # 1 s grace period
        log("server: stop(1).wait() returned")

    log("end of main")
