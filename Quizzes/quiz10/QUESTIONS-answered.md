# CSCI 4061 -- Quiz 10 (answered)

> Archived from the Canvas quiz page
> <https://canvas.umn.edu/courses/579183/quizzes/1259033>
>
> | | |
> |---|---|
> | **Due** | Mon Nov 30, 2026 11:59pm |
> | **Points** | 10 (10 questions, 1 pt each) |
> | **Available** | Nov 16, 2026 12:00am - Nov 30, 2026 11:59pm |
> | **Allowed attempts** | 10 |
> | **Time limit** | none |

> **Note:** Answered copy of `QUESTIONS.md`; every choice cites the Week 10 slides, Lec18 *Python Threading* (Nov 10; Nov 12 was Midterm 2), the Week 11 slides, Lec19 *Python Networking* (Nov 17) and Lec20 *Data Serialization, RPC* (Nov 19), the lecture code for those weeks, or the Lab 11 slides and starter code. Q1-Q8 and Q10 were also checked with small Python programs and `protoc` in the devcontainer.

---

## Quiz Instructions

This quiz focuses on course content introduced in the lectures of Weeks 10 and 11, the reading assignments associated with these lectures, and Labs 10 and 11. To prepare for this quiz, make sure you are familiar with these materials, and review them as necessary.

Credit is earned for this quiz when you submit your answers. You may submit up to ten times before the quiz deadline (usually one week after the quiz's release date).

## Questions

### Question 1

Say we execute the following Python code to create a new condition variable:

``` python
my_cond_var = threading.Condition()
```

How can we acquire and release the lock associated with `my_cond_var`?

- [ ] With `my_cond_var.acquire()` and `my_cond_var.release()`
- [ ] Using `with my_cond_var:`
- [X] Both of the above
- [ ] Trick question: We must always pass a `threading.Lock` instance to the constructor of a condition variable.

> **Why:** Lec18 slide 22: "we call acquire() and release() on the condition variable, but really this interacts with the underlying lock"; slide 23: "Better way to acquire/release the lock is same as before: `with my_cv:`". Choice 4 is wrong: slide 21 says `threading.Condition()` "Creates a new lock that can only be used with this condition variable", and passing one in (`Condition(lock=my_lock)`) is only "Necessary if you want more than one CV to use same lock", as the lecture's `producer_consumer_queue.py` does. Checked: on a bare `threading.Condition()`, `acquire()`/`release()` and `with` each take and drop the lock, and `wait()`/`notify()` work on it.

### Question 2

Which method should be called on a Python socket to send data?

- [ ] `write()`
- [ ] `send()`
- [X] `send()` works but `sendall()` is better
- [ ] None of the above

> **Why:** Lec19 slide 7: "Different names for reading/writing a socket: send() and recv()", plus "Convenience function: sendall() - Calls send() in a loop until all bytes sent out". Every TCP example in the Lec19 code (`question_client_tcp.py`, `question_server_tcp.py`) sends with `sendall()`, and slide 8 says "Use recv() and sendall()". `send()` alone is the trap: it returns how many bytes it sent, which can be fewer than you passed. Checked: a Python socket has no `write` attribute, which rules out choice 1. With a 1 s timeout and no reader, `send()` of 10,000,000 bytes returned 219,264, while `sendall()` delivered all 10,000,000.

### Question 3

Say you set up a handler for `SIGINT` using `signal.signal()` in Python. What happens when the Python process receives a signal of this type?

- [ ] A handler internal to the Python interpreter and written in C executes.
- [ ] If a system call was in progress, it is automatically restarted after your handler runs.
- [ ] Your handler function will be invoked by the interpreter, but only at a time convenient for the interpreter and not immediately.
- [X] All of the above

> **Why:** Lec19 slide 12 lists one choice per bullet: the interpreter "installs its own signal handler (written in C) that: - Resumes a system call if interrupted by the signal - Otherwise, records receipt of the signal - Interpreter will check for received signals after completion of Python "operation", dispatch to your Python-level handler". Slide 10: "Python restarts system calls that fail with an errno value of EINTR, all of which is hidden from the coder". That's why the lecture's `question_server_tcp_signal.py` never leaves `accept()` on Ctrl-C, and `question_server_tcp_signal_fixed.py` adds `settimeout(1.0)` (slide 11). Checked: SIGINT at 0.50 s ran the handler at 0.50 s, but `accept()` carried on and returned only when a client connected at 1.51 s. With SIGINT sent 0.2 s into a single long `sum()` call, the Python handler didn't run until `sum()` returned at 1.38 s.

### Question 4

Which of the following data serialization schemes should you choose if your goal is to maximize readability for humans and ease of debugging?

- [X] JSON
- [ ] Pickle
- [ ] MessagePack
- [ ] Protocol Buffers

> **Why:** Lec19 slide 20: JSON represents data "entirely as text" and is "Very readable"; slide 27 (again in Lec20 slide 3): "Text-Based - Verbose - But easy to read and inspect". Lab 11 slide 5 contrasts "JSON text - Human-readable" with "MessagePack binary - Compact bytes, not readable by eye". Protocol Buffers can't be read without the schema at all (Lec19 slide 32). Pickle is only named on slide 15. Checked: the slides' `Course` record pickles to 82 bytes of binary.

### Question 5

Which of the following data serialization schemes should you choose if your goal is more concise representation of data while keeping data values self-describing?

- [ ] JSON
- [ ] Pickle
- [X] MessagePack
- [ ] Protocol Buffers

> **Why:** Lec19 slide 28: MessagePack is "One of many binary alternatives to JSON - Where possible, encode data in binary", and each value starts with "A byte identifying the type". Slides 29-31 show the keys "Code", "Title", "Easy" and "Languages" encoded in the bytes, so it stays self-describing. Protocol Buffers give that up (slide 32: "discarding requirement that they are self-describing"), and JSON is the verbose baseline. Lab 11 slide 5: CSCI 4061 takes 107 bytes as JSON, 71 as MessagePack. Checked with the slides' `Course` record: 72 bytes of compact JSON, 50 of MessagePack (identical to slide 29), and `msgpack.unpackb()` recovers the field names with no schema. Pickle is binary but came out at 82 bytes, larger than JSON.

### Question 6

Which of the following data serialization schemes should you choose if your goal is to represent data as concisely as possible, and you don't care if messages are self-describing?

- [ ] JSON
- [ ] Pickle
- [ ] MessagePack
- [X] Protocol Buffers

> **Why:** Lec19 slide 32: "Key Idea: Make messages more concise by discarding requirement that they are self-describing. Sender and receiver must know the schema (structure of data, like field names and types) in advance"; "A message can only be understood with both bytes and schema". Checked with the slides' `Course` record: Protocol Buffers 24 bytes (identical to slide 35), against MessagePack 50, compact JSON 72 and Pickle 82, with no field names in the bytes.

### Question 7

What is the role of a *tag* in Protocol Buffers?

- [ ] It allows us to keep track of schema versions for compatibility checks.
- [X] It allows us to more concisely specify the message field corresponding to a value.
- [ ] It marks when a field has been added or removed from a message definition compared to a previous schema version.
- [ ] None of the above

> **Why:** Lec19 slide 33 (Lec20 slide 9), the callout on `int32 code = 1;`: "Field tags - Send these concise tags rather than full field names". Lec20 slide 18: "Encoded data contains tag numbers, no names", which is why "Changing a field name is fine". On slide 36, `0x12` is "Field 2, Length Next" and `0x22` is "Field 4". Choices 1 and 3 are wrong: nothing in a message records a schema version or a field change. Lec20 slide 17 gets compatibility from defaults for missing tags and skipping unknown ones, and slide 18 says to never reuse a removed field's tag.

### Question 8

Which of the following is *not* one of the techniques used by Protocol Buffers to keep messages concise?

- [X] Messages are run through a compression algorithm by default.
- [ ] Integer types use a variable-length encoding, so small values are represented in fewer bytes.
- [ ] Default values, like `0` for `int32` or `false` for a `bool`, are omitted from messages.
- [ ] `repeated` fields are represented as a simple concatenation of individual values.

> **Why:** Lec19 slides 36-38 (Lec20 slides 12-14) walk through every byte of the `Course` message and show the other three techniques: "Field 1 is clever variable-length integer encoding" (4061 in two bytes, `dd 1f`), "Field 3 is omitted: Booleans are false by default", and the `languages` list is `22 01 43` then "22 06 50 79 74 68 6f 6e: Field 4 (again), length 6, "Python"", one value after another. No slide mentions compression, and "Intro OS" sits in the bytes as plain ASCII (`49 6e 74 72 6f 20 4f 53`). Checked: `SerializeToString()` matches slide 35 byte for byte, `Course(code=1)` is `08 01`, and an all-default `Course()` is 0 bytes.

### Question 9

How does an HTTP request specify the data format it expects to see in the corresponding HTTP response?

- [ ] The request must target a URL (e.g., `/courses/CSCI/4061`) that also specifies the expected data type.
- [ ] The `User-Agent` header sent by the client will specify preferred data formats.
- [X] The request may include an `Accept` header with a MIME type for the preferred response format.
- [ ] Trick question: There is no way for a client to state preferences or expectations for data types in HTTP requests.

> **Why:** Lab 11 slide 4: "Accept (request) Client says which format it wants", answered by "Content-Type (response) Server says which format it actually sent", with the MIME types `application/json` and `application/vnd.msgpack`. The Lab 11 starter `course_client.py` requests both formats from the same URL by changing only the header: `look_up_department("CSCI", {"Accept": JSON_MIME})` and `look_up_department("CSCI", {"Accept": MSGPACK_MIME})`. That rules out choice 1: the URL `/courses/<dept>/<number>` (slide 3) names the resource, not its format. No slide ties `User-Agent` to formats; it names the client software (RFC 9110, section 10.1.5).

### Question 10

How is the format of a remote procedure call's input and output data specified in a `.proto` file?

- [ ] When a procedure is declared with the `rpc` keyword, we also include the individual argument types (e.g., `int32`, `bool`) and the return type, just as we would in an ordinary programming language.
- [X] When a procedure is declared with the `rpc` keyword, we specify message types for the argument and return value, and these must be defined with the `message` keyword elsewhere in the file.
- [ ] We provide a reference to a function written in a normal language like C or Python to the `.proto` file, and the input and output data formats are inferred from this code.
- [ ] Trick question: This is not actually specified in a `.proto` file.

> **Why:** Lec20 slide 25: `rpc Question (QuestionRequest) returns (QuestionResponse);`, with `message QuestionRequest { string sentence = 1; }` and `message QuestionResponse` defined separately in the same file. Scalar types like `int32` and `bool` only appear as message fields (slide 28's airline exercise). Choice 3 is backwards: the `.proto` file is compiled into Python code (slide 23), not inferred from it. Checked with `grpc_tools.protoc`: the lecture's `questioner.proto` compiles, but `rpc Add (int32) returns (int32);` fails with "Expected message type." for both types.
