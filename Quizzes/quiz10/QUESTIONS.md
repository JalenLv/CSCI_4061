# CSCI 4061 -- Quiz 10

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
- [ ] Both of the above
- [ ] Trick question: We must always pass a `threading.Lock` instance to the constructor of a condition variable.

### Question 2

Which method should be called on a Python socket to send data?

- [ ] `write()`
- [ ] `send()`
- [ ] `send()` works but `sendall()` is better
- [ ] None of the above

### Question 3

Say you set up a handler for `SIGINT` using `signal.signal()` in Python. What happens when the Python process receives a signal of this type?

- [ ] A handler internal to the Python interpreter and written in C executes.
- [ ] If a system call was in progress, it is automatically restarted after your handler runs.
- [ ] Your handler function will be invoked by the interpreter, but only at a time convenient for the interpreter and not immediately.
- [ ] All of the above

### Question 4

Which of the following data serialization schemes should you choose if your goal is to maximize readability for humans and ease of debugging?

- [ ] JSON
- [ ] Pickle
- [ ] MessagePack
- [ ] Protocol Buffers

### Question 5

Which of the following data serialization schemes should you choose if your goal is more concise representation of data while keeping data values self-describing?

- [ ] JSON
- [ ] Pickle
- [ ] MessagePack
- [ ] Protocol Buffers

### Question 6

Which of the following data serialization schemes should you choose if your goal is to represent data as concisely as possible, and you don't care if messages are self-describing?

- [ ] JSON
- [ ] Pickle
- [ ] MessagePack
- [ ] Protocol Buffers

### Question 7

What is the role of a *tag* in Protocol Buffers?

- [ ] It allows us to keep track of schema versions for compatibility checks.
- [ ] It allows us to more concisely specify the message field corresponding to a value.
- [ ] It marks when a field has been added or removed from a message definition compared to a previous schema version.
- [ ] None of the above

### Question 8

Which of the following is *not* one of the techniques used by Protocol Buffers to keep messages concise?

- [ ] Messages are run through a compression algorithm by default.
- [ ] Integer types use a variable-length encoding, so small values are represented in fewer bytes.
- [ ] Default values, like `0` for `int32` or `false` for a `bool`, are omitted from messages.
- [ ] `repeated` fields are represented as a simple concatenation of individual values.

### Question 9

How does an HTTP request specify the data format it expects to see in the corresponding HTTP response?

- [ ] The request must target a URL (e.g., `/courses/CSCI/4061`) that also specifies the expected data type.
- [ ] The `User-Agent` header sent by the client will specify preferred data formats.
- [ ] The request may include an `Accept` header with a MIME type for the preferred response format.
- [ ] Trick question: There is no way for a client to state preferences or expectations for data types in HTTP requests.

### Question 10

How is the format of a remote procedure call's input and output data specified in a `.proto` file?

- [ ] When a procedure is declared with the `rpc` keyword, we also include the individual argument types (e.g., `int32`, `bool`) and the return type, just as we would in an ordinary programming language.
- [ ] When a procedure is declared with the `rpc` keyword, we specify message types for the argument and return value, and these must be defined with the `message` keyword elsewhere in the file.
- [ ] We provide a reference to a function written in a normal language like C or Python to the `.proto` file, and the input and output data formats are inferred from this code.
- [ ] Trick question: This is not actually specified in a `.proto` file.
