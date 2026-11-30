import json
from http import HTTPStatus

import msgpack
import requests

BASE_URL = "http://44.203.146.22/courses"
JSON_MIME = "application/json"
MSGPACK_MIME = "application/vnd.msgpack"


def look_up_department(department_code: str, request_headers: dict[str, str]) -> None:
    # Submit an HTTP GET request
    url = f"{BASE_URL}/{department_code}"
    r = requests.get(url, headers=request_headers)
    if r.status_code == HTTPStatus.NOT_FOUND:
        print(f"Error: Department {department_code} not found")
        return

    # Get the content type and length from response headers
    content_type = r.headers["Content-Type"]
    content_length = r.headers["Content-Length"]
    print(f"Received response of type '{content_type}' with {content_length} bytes")

    # Decode the result based on the reported content type
    if content_type == JSON_MIME:
        result = json.loads(r.content)
    elif content_type == MSGPACK_MIME:
        result = msgpack.unpackb(r.content, raw=False)
    else:
        raise ValueError(f"Unknown response content type '{content_type}'")
    print(f"{department_code} Department listing contains {len(result)} courses")


def look_up_course(
    department_code: str, number: int, request_headers: dict[str, str]
) -> None:

    # TODO Submit an HTTP GET request to the appropriate URL
    # and with the specified request headers

    # Then print out the response's content type and content length

    # Finally, decode the result based on the content type
    # and print out the course's information
    # Don't forget to handle the case where a course is not found!
    raise NotImplementedError


if __name__ == "__main__":
    look_up_department("PHYS", {"Accept": JSON_MIME})
    look_up_department("CSCI", {"Accept": JSON_MIME})
    look_up_department("CSCI", {"Accept": MSGPACK_MIME})

    print()

    look_up_course("CSCI", 4061, {"Accept": JSON_MIME})

    # TODO Fill in the header information for the requests so that
    # they accept only the specified content type in the response
    look_up_course("CSCI", 4061, {})  # Accept only msgpack
    look_up_course("MATH", 4707, {})  # Accept only JSON
    look_up_course("MATH", 4707, {})  # Accept only msgpack
    look_up_course("CHEM", 4707, {})  # Accept only JSON
