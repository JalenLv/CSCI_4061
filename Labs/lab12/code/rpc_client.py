import course_catalog_pb2
import course_catalog_pb2_grpc
import grpc

SERVER_PORT = 4061
DEPARTMENT_LOOKUPS = ["MATH", "CHEM", "PHYS"]
COURSE_LOOKUPS = [
    ("CSCI", 4061),
    ("CSCI", 1113),
    ("CHEM", 2303),
    ("CHEM", 1031),
    ("CSCI", 5304),
    ("MATH", 2263),
    ("CHEM", 4321),
    ("CHEM", 4707),
    ("MATH", 4707),
]


def look_up_departments(stub: course_catalog_pb2_grpc.CourseCatalogStub) -> None:
    for department_code in DEPARTMENT_LOOKUPS:
        # Create request message
        department_request = course_catalog_pb2.DepartmentRequest(
            department_code=department_code
        )

        # Call remote procedure, iterate through the streamed results
        try:
            for course_listing in stub.DepartmentLookup(department_request):
                print(course_listing)
        except grpc.RpcError as e:
            error_code = e.code()
            if error_code == grpc.StatusCode.NOT_FOUND:
                print(f"Department {department_code} not found\n")
            else:
                print(f"RPC request failed: {error_code}")


def look_up_courses(stub: course_catalog_pb2_grpc.CourseCatalogStub) -> None:
    for department_code, course_number in COURSE_LOOKUPS:
        print(f"Looking up {department_code} {course_number}...")

        # TODO Build request message
        course_request = course_catalog_pb2.CourseRequest(
            department_code=department_code, number=course_number
        )

        # TODO Call remote procedure and output result
        # Don't forget to handle the case where the server can't find the requested course
        try:
            course_listing = stub.CourseLookup(course_request)
            print(course_listing)
        except grpc.RpcError as e:
            error_code = e.code()
            if error_code == grpc.StatusCode.NOT_FOUND:
                print("Course not found\n")
            else:
                print(f"RPC request failed: {error_code}")


if __name__ == "__main__":
    with grpc.insecure_channel(f"localhost:{SERVER_PORT}") as channel:
        # Create service stub for RPC calls
        stub = course_catalog_pb2_grpc.CourseCatalogStub(channel)

        # Look up department course listings
        look_up_departments(stub)

        # Look up specific courses
        look_up_courses(stub)
