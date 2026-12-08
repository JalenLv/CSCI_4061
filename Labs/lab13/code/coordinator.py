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
    raise NotImplementedError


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
