# Author: John Kolb <jhkolb@umn.edu>
# SPDX License Identifier: GPL-3.0-or-later
import enum
import sys
from concurrent import futures

import grpc
import two_phase_commit_pb2
import two_phase_commit_pb2_grpc

# Hard-coded votes for each transaction ID and each 2PC participant
# Indexed by participant ports
VOTE_COMMIT = {
    4061: [True, True, False, True, True, True],
    4062: [True, True, True, False, True, True],
    4063: [True, True, True, True, False, True],
}


# Represents the current state of a replica
# INIT: Waiting to vote on a new transaction
# VOTED_COMMIT: Voted to commit, awaiting confirmation from coordinator
# VOTED_ABORT: Voted to abort, awaiting confirmation from coordinator
class State(enum.Enum):
    INIT = enum.auto()
    VOTED_COMMIT = enum.auto()
    VOTED_ABORT = enum.auto()


class TwoPhaseCommitParticipant(
    two_phase_commit_pb2_grpc.TwoPhaseCommitParticipantServicer
):
    current_state: State
    port_num: int
    data: dict[str, str]
    pending_key: str
    pending_value: str

    def __init__(self, port: int) -> None:
        self.current_state = State.INIT
        self.port_num = port
        self.data = {}
        self.pending_key = ""
        self.pending_value = ""

    def TransactionVote(
        self, request: two_phase_commit_pb2.VoteRequest, context: grpc.ServicerContext
    ) -> two_phase_commit_pb2.VoteReply:
        print(f"Received vote request. Key = {request.key}. Value = {request.value}")

        if self.current_state != State.INIT:
            print(
                "Error: Invalid vote request. Previous transaction is still pending confirmation."
            )
            context.abort(
                grpc.StatusCode.FAILED_PRECONDITION,
                "Previous transaction is still pending confirmation",
            )

        if VOTE_COMMIT[self.port_num][request.transaction_id]:
            print("Voting to commit")
            self.pending_key = request.key
            self.pending_value = request.value
            self.current_state = State.VOTED_COMMIT
            return two_phase_commit_pb2.VoteReply(commit=True)
        else:
            print("Voting to abort")
            self.current_state = State.VOTED_ABORT
            return two_phase_commit_pb2.VoteReply(commit=False)

    def RecordDecision(
        self,
        request: two_phase_commit_pb2.DecisionAnnouncement,
        context: grpc.ServicerContext,
    ) -> two_phase_commit_pb2.DecisionConfirmation:
        print(f"Received decision result. Commit = {request.commit}")
        if self.current_state == State.INIT:
            print("Error: Invalid decision result. No pending transaction to confirm")
            context.abort(
                grpc.StatusCode.FAILED_PRECONDITION, "No pending transaction to confirm"
            )
        elif self.current_state == State.VOTED_ABORT:
            if request.commit:
                context.abort(
                    grpc.StatusCode.INVALID_ARGUMENT,
                    "Attempt to commit previously rejected transaction",
                )
            else:
                print("Aborting transaction")
                self.current_state = State.INIT
                return two_phase_commit_pb2.DecisionConfirmation(acknowledged=True)
        else:  # self.current_state == State.VOTED_COMMIT
            self.current_state = State.INIT
            if request.commit:
                print("Committing transaction")
                self.data[self.pending_key] = self.pending_value
                print(f"Data = {self.data}")
            else:
                print("Aborting transaction")
            return two_phase_commit_pb2.DecisionConfirmation(acknowledged=True)


if __name__ == "__main__":
    if len(sys.argv) < 2:
        print(f"Usage: {sys.argv[0]} server_port_num")
        sys.exit(1)
    try:
        server_port = int(sys.argv[1])
    except ValueError:
        print("Error: Invalid port number")
        sys.exit(1)

    server = grpc.server(futures.ThreadPoolExecutor(max_workers=10))
    two_phase_commit_pb2_grpc.add_TwoPhaseCommitParticipantServicer_to_server(
        TwoPhaseCommitParticipant(server_port), server
    )
    server.add_insecure_port(f"localhost:{server_port}")
    server.start()
    try:
        server.wait_for_termination()
    except KeyboardInterrupt:
        stopped = server.stop(grace=3)
        stopped.wait()
