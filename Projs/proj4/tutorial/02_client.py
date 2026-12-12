# Lesson 3: a gRPC client
# Run, with 02_server.py already running in another terminal:
#   python3 02_client.py [port]          run demos 1-5 against the server
#   python3 02_client.py <port> nobody   demo 6: call a port where no server listens
#   python3 02_client.py <port> wait     demo 7: start this BEFORE the server
import sys
import time

import grpc
import toy_pb2
import toy_pb2_grpc

DEFAULT_PORT = 50061


def demo_blocking(stub: toy_pb2_grpc.CalcStub) -> None:
    # A plain call blocks until the reply arrives, like a local function call
    reply = stub.Square(toy_pb2.SquareRequest(job_id=1, numbers=[1, 2, 3]))
    print(f"1. job {reply.job_id} -> {list(reply.squares)}")


def demo_abort(stub: toy_pb2_grpc.CalcStub) -> None:
    # A failed call raises grpc.RpcError; code() says why
    try:
        stub.Square(toy_pb2.SquareRequest(job_id=2))  # no numbers: the server aborts
    except grpc.RpcError as e:
        print(f"2. failed with {e.code()}, details {e.details()!r}")


def demo_deadline(stub: toy_pb2_grpc.CalcStub) -> None:
    # timeout= sets a deadline: give up if no reply within that many seconds
    start = time.time()
    try:
        stub.Square(toy_pb2.SquareRequest(job_id=3, numbers=[2], delay_sec=2), timeout=0.5)
    except grpc.RpcError as e:
        print(f"3. failed after {time.time() - start:.1f}s with {e.code()}")
    time.sleep(2)  # watch the server's terminal: job 3 is still running over there


def demo_futures(stub: toy_pb2_grpc.CalcStub) -> None:
    # .future() sends the request and returns at once with a grpc.Future
    start = time.time()
    calls = {}
    for job in [14, 12, 13, 11]:
        request = toy_pb2.SquareRequest(job_id=job, numbers=[job], delay_sec=1)
        calls[job] = stub.Square.future(request)
    print(f"4. sent 4 requests in {time.time() - start:.2f}s")
    # result() blocks until that call's reply is in. Waiting in a fixed order costs
    # nothing: the server is working on all four meanwhile.
    for job in sorted(calls):
        reply = calls[job].result()
        print(f"4. job {job} -> {list(reply.squares)} at {time.time() - start:.1f}s")


def demo_future_errors(stub: toy_pb2_grpc.CalcStub) -> None:
    # With futures the error comes out of result(), so catch it around result()
    calls = {
        21: stub.Square.future(toy_pb2.SquareRequest(job_id=21, numbers=[5]), timeout=1),
        22: stub.Square.future(toy_pb2.SquareRequest(job_id=22), timeout=1),
        23: stub.Square.future(
            toy_pb2.SquareRequest(job_id=23, numbers=[6], delay_sec=3), timeout=1
        ),
    }
    for job in sorted(calls):
        try:
            reply = calls[job].result()
            print(f"5. job {job} -> {list(reply.squares)}")
        except grpc.RpcError as e:
            # StatusCode is an enum: compare with ==, like matching on a variant
            if e.code() == grpc.StatusCode.DEADLINE_EXCEEDED:
                print(f"5. job {job} took too long")
            else:
                print(f"5. job {job} failed: {e.code().name}")


def demo_nobody_home(port: int) -> None:
    # Creating a channel connects nothing yet, so this line succeeds with no server
    with grpc.insecure_channel(f"localhost:{port}") as channel:
        stub = toy_pb2_grpc.CalcStub(channel)
        request = toy_pb2.SquareRequest(job_id=6, numbers=[1])
        for wait in [False, True]:
            start = time.time()
            try:
                stub.Square(request, timeout=3, wait_for_ready=wait)
            except grpc.RpcError as e:
                print(
                    f"6. wait_for_ready={wait}: failed after "
                    f"{time.time() - start:.1f}s with {e.code()}"
                )


def demo_wait_for_ready(port: int) -> None:
    with grpc.insecure_channel(f"localhost:{port}") as channel:
        stub = toy_pb2_grpc.CalcStub(channel)
        print("7. calling with wait_for_ready=True; start the server now")
        start = time.time()
        reply = stub.Square(
            toy_pb2.SquareRequest(job_id=7, numbers=[7]), wait_for_ready=True
        )
        print(f"7. job {reply.job_id} -> {list(reply.squares)} after {time.time() - start:.1f}s")


if __name__ == "__main__":
    port = int(sys.argv[1]) if len(sys.argv) > 1 else DEFAULT_PORT
    mode = sys.argv[2] if len(sys.argv) > 2 else "demos"

    if mode == "nobody":
        demo_nobody_home(port)
    elif mode == "wait":
        demo_wait_for_ready(port)
    else:
        # One channel (one connection) per server, shared by every call to it.
        # 'with' closes it at the end; without 'with', call channel.close().
        with grpc.insecure_channel(f"localhost:{port}") as channel:
            stub = toy_pb2_grpc.CalcStub(channel)  # has one method per rpc
            demo_blocking(stub)
            demo_abort(stub)
            demo_deadline(stub)
            demo_futures(stub)
            demo_future_errors(stub)
