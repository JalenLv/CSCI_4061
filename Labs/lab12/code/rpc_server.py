import json
from collections.abc import Iterator
from concurrent import futures

import course_catalog_pb2
import course_catalog_pb2_grpc
import grpc

SERVER_PORT = 4061
COURSE_DATA_FILE = "test_cases/resources/courses.json"


class CourseCatalogServicer(course_catalog_pb2_grpc.CourseCatalogServicer):
    def __init__(self) -> None:
        # Read in JSON course listing
        with open(COURSE_DATA_FILE) as f:
            self.courses = json.load(f)

    # Handle a request to list all of a department's courses
    def DepartmentLookup(
        self,
        request: course_catalog_pb2.DepartmentRequest,
        context: grpc.ServicerContext,
    ) -> Iterator[course_catalog_pb2.CourseReply]:
        department_listing = self.courses.get(request.department_code)
        if department_listing is None:
            context.abort(
                grpc.StatusCode.NOT_FOUND,
                f"Department {request.department_code} not found",
            )

        department_name = department_listing["name"]
        # Stream each course listed under the department back to the client
        for course_number, course_listing in department_listing["courses"].items():
            yield course_catalog_pb2.CourseReply(
                number=int(course_number),
                department_code=request.department_code,
                department_name=department_name,
                name=course_listing["name"],
                id=course_listing["id"],
                enrolled=course_listing["enrolled"],
                capacity=course_listing["capacity"],
            )

    # Handle a request to look up a specific course
    def CourseLookup(
        self, request: course_catalog_pb2.CourseRequest, context: grpc.ServicerContext
    ) -> course_catalog_pb2.CourseReply:
        department_listing = self.courses.get(request.department_code)
        if department_listing is None:
            context.abort(
                grpc.StatusCode.NOT_FOUND,
                f"Department {request.department_code} not found",
            )

        course_listing = department_listing.get("courses").get(str(request.number))
        if course_listing is None:
            context.abort(
                grpc.StatusCode.NOT_FOUND,
                f"Course {request.department_code} {request.number} not found",
            )

        return course_catalog_pb2.CourseReply(
            number=request.number,
            department_code=request.department_code,
            department_name=department_listing["name"],
            name=course_listing["name"],
            id=course_listing["id"],
            enrolled=course_listing["enrolled"],
            capacity=course_listing["capacity"],
        )


if __name__ == "__main__":
    server = grpc.server(futures.ThreadPoolExecutor(max_workers=10))
    course_catalog_pb2_grpc.add_CourseCatalogServicer_to_server(
        CourseCatalogServicer(), server
    )
    server.add_insecure_port(f"localhost:{SERVER_PORT}")
    server.start()
    try:
        server.wait_for_termination()
    except KeyboardInterrupt:
        stopped = server.stop(grace=3)
        stopped.wait()
