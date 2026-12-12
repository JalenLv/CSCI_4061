# Generates toy_pb2.py and toy_pb2_grpc.py from toy.proto, like proj4's Makefile
all: toy_pb2.py toy_pb2_grpc.py

toy_pb2.py toy_pb2_grpc.py &: toy.proto
	python3 -m grpc_tools.protoc -I. --pyi_out=. --python_out=. --grpc_python_out=. $^

clean:
	rm -rf toy_pb2.py toy_pb2_grpc.py *.pyi __pycache__
