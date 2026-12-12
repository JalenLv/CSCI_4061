# CSCI 4061 (Fall 2026) — agent guide

Coursework for UMN CSCI 4061, Introduction to Operating Systems: C system
programming on Unix (processes, I/O, signals, IPC, threads, networking) and
Python (C extensions, threads, sockets, serialization, gRPC). Everything here
is graded work the owner writes themselves. That shapes most of the rules
below.

## Ground rules

- **The owner does their own coursework.** Explain, review, run tests and
  report results. Don't edit their solutions (lab `code/`, `QUESTIONS.txt`,
  `Projs/*/code/`) unless asked; describe bugs and let them fix them. Reading
  their files is fine.
- **Agent-owned files** (`Projs/projN/claudes-impl/`, `Projs/projN/tutorial/`,
  `QUESTIONS-answered.md`) are the exception: agents may edit them freely.
- Don't commit or push unless asked. Check `git log` first for message
  conventions and existing commits. No `Co-Authored-By` on the owner's work
  (any `code/` change, their quiz answers); commit it apart from agent work.

## Layout

```
.devcontainer/             Course Docker image
Labs/labNN/*.pdf           Lab slides
Labs/labNN/code/           Unpacked starter zip, completed in place
Projs/projN/desc/          Spec, converted from the Canvas page to projectN.md, plus figures
Projs/projN/quiz/          Project quiz, converted from Canvas to QUESTIONS.md, plus the agent's answered copy
Projs/projN/code/          Unpacked starter zip, completed in place (the owner's submission)
Projs/projN/claudes-impl/  Agent-owned reference implementation, if one was requested
Projs/projN/tutorial/      Agent-owned primer with toy demos, if one was requested
Quizzes/quizNN/            Weekly quiz, laid out like a project quiz
```

The history follows a fixed pattern: `Init labNN` or `Init projN` commits the
starter code and spec, and `Complete labNN` commits the finished work.

## The devcontainer

Everything builds and runs in the course image, defined by `.devcontainer/`:
Ubuntu 22.04 with gcc, gdb, valgrind, clang-format 19, Python 3.10 (plus
`grpcio`, `grpcio-tools`, `msgpack` and `requests` from pip), testius and
socrates, plus the POSIX man pages. The owner uses it through VS Code; agents
run it with `docker run`. It's likely already built locally, and the tests
are only guaranteed to behave the same inside it. From the repo root:

```sh
IMG=$(docker images --format '{{.Repository}}:{{.Tag}}' | grep '^vsc-csci_4061' | head -1)
docker run --rm -i \
  --ulimit nofile=1024:1024 --cap-add SYS_PTRACE \
  --security-opt seccomp=unconfined \
  -v "$PWD":/work -w /work/<path/to/code> \
  "$IMG" bash -lc '<command>'
```

- Use `-it` instead of `-i` to drive a program interactively or to get a shell.
- The container runs as root (the image's default, and VS Code's). Don't pass
  `--user`: some starter build steps only work as root (a reference's
  `NOTES.md` records the cases).

## Building and testing

C builds use `-Wall -Werror -g`, so any warning fails the build. Every `code/`
Makefile has `make test` and `make clean-tests`, and most also have `make` and
`make clean`, so read it.

**testius** is the course test runner. Each `code/` dir has a JSON manifest
under `test_cases/`.

- `make test testnum=N` runs one test. All project Makefiles support it, some
  labs do; check the Makefile. The runner itself takes `-v -n N`.
- Input files can contain `^C`, `^Z` and `^D` lines; testius sends them as
  real keystrokes through a pty.
- Don't put a literal `$` mid-line in an input file: testius takes output
  ending in `$` as the prompt and can send the next line early.
- `{{…}}` in an input or expected-output file holds a shell command, and
  testius replaces it with the command's stripped stdout before the test runs
  (`{{pwd}}`, `{{echo $HOME}}`, `{{wc test_cases/resources/nums.txt}}`). One
  per line; any stderr aborts the test.
- `"type": "sequence"` tests run several named processes in steps: `start`
  launches one in the background, `run` launches one and waits, `finish` waits
  for one already started. Each process has its own expected output. A process
  that doesn't exit costs the suite's `timeout` (default 10 s), and a sequence
  scores all or nothing.
- `test_results/` is emptied at the start of each run. `*-results.tmp` is a
  side-by-side diff; `*-valgrd.tmp` the valgrind log when `use_valgrind` is set
  (any non-empty string, even `"n"`; `false` turns it off).

**Extra tests from a reference implementation** live in its `test_cases/extra/`.
They're written to the spec, so they stand in for hidden tests against the
owner's code. Don't add them to `code/`: make a scratch copy of it, drop the
extra tests into the copy's `test_cases/`, and run testius there. The
reference's `NOTES.md` has the commands.

## Code style

There's no `.clang-format` in the repo. C starter code matches `{BasedOnStyle:
LLVM, IndentWidth: 4, ColumnLimit: 100, SpacesBeforeTrailingComments: 4,
SpaceAfterCStyleCast: true}`. Python starter code is Black-formatted at the
default 88 columns; Black isn't in the image.

## Labs

Each lab has a QUIZ and a CODE part; `make zip` builds the Gradescope upload.

- **QUIZ:** change `( )` to `(X)` in `QUESTIONS.txt` and nothing else.
  `socrates` checks against a hash, so the answers can't be read from the repo.
  `QUESTIONS.txt.bak` is the pristine copy.
- **CODE:** complete the files the lab names.
- **Targets:** `make test-quiz`, `make test-code`, `make test`, `make zip`. The
  targets differ slightly between labs, so check `make help`.

| Lab | Topic |
|---|---|
| lab01 | `fork()`, `exec()`, `wait()` |
| lab02 | Signals, job control, file descriptors, `dup2()` redirection |
| lab03 | Catching SIGINT with `sigaction()`, `SA_RESTART`, a global flag |
| lab04 | Pipes: `pipe()`, `fork()`, `dup2()` to run `sort -n … \| tail -n 10` |
| lab05 | Shared memory with `mmap()`, splitting work across forked worker processes |
| lab06 | A Python C extension: `PyArg_ParseTuple`, building a list to return, `PyErr_*` |
| lab07 | Threads: `pthread_create()`/`pthread_join()`, a mutex, Thread Sanitizer |
| lab08 | A bounded producer-consumer queue with a mutex and condition variables |
| lab09 | A TCP HTTP client: `getaddrinfo()`, `socket()`, `connect()`, an HTTP/1.0 `GET` |
| lab10 | A semaphore-based barrier with Python `threading` |
| lab11 | Web APIs with `requests`: the `Accept` header, JSON vs MessagePack. The test queries a course-run server, so it needs network access |
| lab12 | gRPC: finishing a client for a provided course-catalog server (unary and streaming RPCs) |

## Projects

- **Spec:** `Projs/projN/desc/projectN.md`, made from the saved Canvas page
  with the `canvas-page-to-markdown` skill. Never commit the raw HTML: it
  embeds session tokens and the owner's name and email. Delete the saved page
  (`.html` and `_files/`) once converted.
- **Quiz:** `Projs/projN/quiz/QUESTIONS.md`, same skill: `### Question N`, one
  `- [ ]` per choice (the owner marks `[X]`), header like the spec's.
  The agent's `QUESTIONS-answered.md` adds one `[X]` and a `> **Why:**` citing
  the source per question.
- **Grading** (check each new spec): proj1–3 were quiz 10%, automated tests 40%
  (public plus hidden), oral exam on the submitted code 40%, manual
  error-checking review 10%. proj4 drops the error-checking review: tests 45%,
  oral 45%.
- **What gets graded:** only the files marked `EDIT` in the spec's
  starter-code table; the autograder restores every other file.
- **Error handling the TAs expect** (graded in proj1–3): check every return
  value that can signal an error, report it the way the spec says (usually
  `perror("<function>")`), and free or close everything on every error path.
  Output is diffed exactly, so use the exact message strings the spec gives.
  What happens after an error differs by program: read the spec's
  error-handling section.

| Project | What | Due | Reference notes |
|---|---|---|---|
| proj1 | `swish`, a job-control shell: `cd`/`pwd`, `fork`/`exec`, `<` `>` `>>`, process groups, `fg`/`bg`/`wait-for`/`wait-all` | Fri 10/02 11:59pm (Gradescope) | `Projs/proj1/claudes-impl/NOTES.md` |
| proj2 | `part1/`: `\|` pipelines for `swish` (`pipe()`, `dup2()`, a provided `run_command()`). `part2/`: parallel Hadamard product three ways (pipe, shared memory, threads) as a Python C extension | Fri 10/30 11:59pm (Gradescope); quiz Fri 10/16 | `Projs/proj2/claudes-impl/NOTES.md` |
| proj3 | `part1/`: multi-threaded HTTP server in C (sockets, a thread pool over a bounded queue, `SIGINT` shutdown, TSAN). `part2/`: the same in Python | Fri 11/20 11:59pm (Gradescope); quiz Fri 11/06 | `Projs/proj3/claudes-impl/NOTES.md` |
| proj4 | Federated learning in Python over gRPC: a coordinator and workers (register, train, shutdown), shard assignment, then deadlines, quorum, failover and rejoin | Fri 12/11 11:59pm (Gradescope); quiz Wed 12/02 | `Projs/proj4/claudes-impl/NOTES.md` |

## Weekly quizzes

`Quizzes/quizNN/` holds the weekly Canvas quiz on the week's lectures and lab,
converted and answered like a project quiz. The lecture slides and code packs
aren't in the repo; ask the owner where they are (`LecNN <topic>.pdf`). Match
"Week N" to lectures by the date on each title slide.

## Pitfalls

- **Root-owned files.** Docker may be rootful, so container root is host root
  and everything a build or test writes into the mount is root-owned on the
  host (not so under rootless Docker or podman). The host user then can't
  delete or overwrite those files. So run `make clean clean-tests` inside the
  container before host-side `git clean`, edits or deletes, and never commit
  from inside it: that leaves `.git` root-owned and breaks host git (`chown`
  fixes it). On a permission error, check `find . -user root` first.
- **Pure-Python labs.** Lab10 and lab11 have no `make clean`, and plain `make`
  only prints help. `make clean clean-tests` stops at the missing `clean`
  without cleaning anything; run `make clean-tests` alone.
- **Build output.** Lab01 and lab02's `code/` have no `.gitignore`. From lab03
  on, the owner's first `Complete` commit adds one (binaries, `*.o`,
  `test_results/`, the submission zip, test scratch files). Until then, build
  and test output shows up as untracked; don't commit it. The lab01, lab02 and
  lab04 zips are tracked.
- **Generated gRPC code.** In gRPC code (lab12, proj4), `make` generates
  `*_pb2.py`, `*_pb2_grpc.py` and `.pyi` stubs from the `.proto`, and
  `make clean` deletes them.
- **Provided objects.** Starter code can ship prebuilt objects the Makefile
  links against (proj2's `part1/swish_funcs_provided_*.o`). A blanket `*.o`
  rule hides them, so whitelist them (`!swish_funcs_provided_*.o`) and keep
  them tracked.
- **Starter-code commits.** Starter code goes in its own `Init` commit without
  `Co-Authored-By`, even when an agent makes the commit.
- **Messages the spec doesn't define.** Where the spec leaves a message open,
  a reference's extra tests expect the reference's wording. Different wording
  in the owner's code is a wording difference, not a bug; to align them, change
  the reference, not the owner's code. A crash is still a bug.
- **Ports linger.** After a C server closes connections, its port can't be
  bound for about a minute; give each server run its own port.
