AN = lab12
SHELL = /bin/bash
CWD = $(shell pwd | sed 's/.*\///g')

.PHONY: help test test-quiz test-code clean clean-tests

course_catalog_pb2.py course_catalog_pb2_grpc.py &: course_catalog.proto
	python3 -m grpc_tools.protoc -I. --pyi_out=. --python_out=. --grpc_python_out=. $^

test: course_catalog_pb2.py course_catalog_pb2_grpc.py
	testius test_cases/tests.json

test-quiz: course_catalog_pb2.py course_catalog_pb2_grpc.py
	testius test_cases/tests.json -v -n 1

test-code: course_catalog_pb2.py course_catalog_pb2_grpc.py
	testius test_cases/tests.json -v -n 2

clean:
	rm -rf course_catalog_pb2.py course_catalog_pb2_grpc.py *.pyi __pycache__

clean-tests:
	rm -rf test_results

zip: clean clean-tests
	rm -f $(AN)-code.zip
	cd .. && zip "$(CWD)/$(AN)-code.zip" -r "$(CWD)" -x "$(CWD)/test_cases/*"
	@echo Zip created in $(AN)-code.zip
	@if (( $$(stat -c '%s' $(AN)-code.zip) > 10*(2**20) )); then echo "WARNING: $(AN)-code.zip seems REALLY big, check there are no abnormally large test files"; du -h $(AN)-code.zip; fi
	@if (( $$(unzip -t $(AN)-code.zip | wc -l) > 256 )); then echo "WARNING: $(AN)-code.zip has 256 or more files in it which may cause submission problems"; fi

help:
	@echo 'Typical usage is:'
	@echo '  > make                          # build all programs'
	@echo '  > make zip                      # create a zip file for submission'
	@echo '  > make test                     # run all tests'
	@echo '  > make test-quiz                # run tests that verify quiz answers'
	@echo '  > make test-code                # run tests that verify code is correct'
