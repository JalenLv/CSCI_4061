import grpc
import two_phase_commit_pb2
import two_phase_commit_pb2_grpc

# Assumed ports for 2PC participants
PARTICIPANT_PORTS = [4061, 4062, 4063]

#  Sequence of key/value pairs to add to replicated dataset
KV_UPDATES = [
    ("United States", "Washington, D.C."),
    ("Canada", "Ottawa"),
    ("Chile", "Santiago"),
    ("France", "Paris"),
    ("Egypt", "Cairo"),
    ("Japan", "Tokyo"),
]


# Attempt to add a new key/value pair to the dataset
# Run the proposed change through 2PC to ensure agreement among all replicas
def execute_update(
    stubs: list[two_phase_commit_pb2_grpc.TwoPhaseCommitParticipantStub],
    transaction_id: int,
    key: str,
    value: str,
) -> None:
    vote_request = two_phase_commit_pb2.VoteRequest(
        transaction_id=transaction_id, key=key, value=value
    )

    # Phase 1: collect votes one participant at a time
    for i, stub in enumerate(stubs):
        vote_reply = stub.TransactionVote(vote_request)
        if not vote_reply.commit:
            # Abort: tell this participant and everyone who already voted,
            # and don't ask the remaining participants
            abort = two_phase_commit_pb2.DecisionAnnouncement(commit=False)
            for voted_stub in stubs[: i + 1]:
                voted_stub.RecordDecision(abort)
            return

    # Phase 2: unanimous vote to commit
    commit = two_phase_commit_pb2.DecisionAnnouncement(commit=True)
    for stub in stubs:
        stub.RecordDecision(commit)


if __name__ == "__main__":
    channels = []
    try:
        for port in PARTICIPANT_PORTS:
            channel = grpc.insecure_channel(f"localhost:{port}")
            channels.append(channel)
        stubs = [
            two_phase_commit_pb2_grpc.TwoPhaseCommitParticipantStub(channel)
            for channel in channels
        ]

        # Use 'enumerate' to generate transaction IDs 0, 1, 2, ...
        for i, (key, value) in enumerate(KV_UPDATES):
            execute_update(stubs, i, key, value)
    finally:
        for channel in channels:
            channel.close()
