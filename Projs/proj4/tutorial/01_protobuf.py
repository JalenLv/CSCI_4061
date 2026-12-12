# Lesson 2: protobuf messages, no network involved
# Run: make && python3 01_protobuf.py
import toy_pb2

# Build a message with keyword arguments, one per field in toy.proto
req = toy_pb2.SquareRequest(job_id=7, numbers=[3.0, 1.5], delay_sec=0.5)
print("1. print(req) shows protobuf's text format:")
print(req, end="")

# Scalar fields read back as plain Python values
print(f"2. req.job_id = {req.job_id!r}, req.delay_sec = {req.delay_sec!r}")

# A repeated field looks like a list, but it is protobuf's own container type
print(f"3. req.numbers = {req.numbers}, type {type(req.numbers).__name__}")
print(f"   list(req.numbers) = {list(req.numbers)}, type {type(list(req.numbers)).__name__}")
print(f"   sorted(req.numbers) = {sorted(req.numbers)}, type {type(sorted(req.numbers)).__name__}")

# It supports append/extend/len/iteration/indexing, but not assignment
req.numbers.append(4.0)
try:
    req.numbers = [9.0]
except AttributeError as e:
    print(f"4. req.numbers = [...] raised AttributeError: {e}")

# proto3: a field you never set reads as its default (0, 0.0, "", empty repeated)
empty = toy_pb2.SquareRequest()
print(f"5. empty: job_id={empty.job_id}, numbers={list(empty.numbers)}, delay_sec={empty.delay_sec}")

# On the wire a message is just bytes, keyed by field NUMBER, not by name
data = req.SerializeToString()
print(f"6. serialized to {len(data)} bytes: {data!r}")
print(f"   parsed back as a SquareRequest: equal to req? {toy_pb2.SquareRequest.FromString(data) == req}")

# SquareReply also has field 1 (int32) and field 2 (repeated double), so the same
# bytes parse as a SquareReply. Field 3 has no meaning there and is ignored.
mixed_up = toy_pb2.SquareReply.FromString(data)
print(f"7. the same bytes as a SquareReply: job_id={mixed_up.job_id}, squares={list(mixed_up.squares)}")
