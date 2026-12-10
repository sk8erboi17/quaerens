---
name: software
description: Build a program in any language: choose the stack, write it, build and run it for real, debug from the actual errors, test it.
requires: cc, make, python3, node, go, cargo, swift, java, dart
---
# Software: write it, run it, fix it

## Choose
- The language and the libraries: the ones the user named; else the ones the project already uses (read its build files: Makefile, package.json, pyproject.toml, Cargo.toml, go.mod); else the simplest that is installed (the environment lists what was found).
- Keep the design small: one entry point, clear modules, no framework the task does not need.
- Write the requirements with todo, each with the run that will show it met ("prints usage with --help", "exit code 2 on a missing file").

## Build and run, for real
- After writing, build and run at once; never report a program you did not run.
- Run it as the user will: the real command, real arguments, a real input file. Try the edge cases the requirements name (empty input, a missing file, a bad argument) and read the exit code (`echo "exit $?"`).
- There is no terminal: a command cannot ask questions. Use non-interactive flags (`-y`, `--yes`, `CI=1`, `npm init -y`).
- A server or a GUI that does not end: start it in the background and stop it yourself:
  `./server > server.log 2>&1 & echo $! > server.pid; sleep 1; curl -s localhost:8080/health; kill $(cat server.pid)`.
- Dependencies stay in the project: Python in a virtualenv (`python3 -m venv .venv && .venv/bin/pip install -q PKG`, then `.venv/bin/python`), Node in `node_modules` (`npm install PKG`). Never install globally without asking. Record them (requirements.txt, package.json).

## Debug from the actual error
1. Reproduce: the smallest command that shows the failure.
2. Read the first error, not the last: compilers cascade.
3. Find the cause in the code (read the lines it names) before changing anything; change one thing at a time, then run again.
4. When the cause is not visible, print the values on the way (to stderr), or use a debugger: `lldb -b -o run -o bt -- ./prog args` gives the backtrace of a crash; `python3 -X faulthandler`, `node --trace-uncaught`.
5. Take the debugging prints out when the bug is fixed.

## Test
- Use the language's own runner: `python3 -m pytest` if installed, else `python3 -m unittest`; `node --test`; `go test ./...`; `cargo test`; for C a small `tests.c` with assert and a `make test` target.
- A test that never failed proves little: check once that it fails when the code is wrong.
- Report each requirement with the command that showed it, and its output.

## Formal claims inside software
A claim about the code's complexity, correctness, termination or an invariant is formal work: it goes to quaerens (load skill formal-reasoning). Tests and runs show behaviour on the inputs tried; they do not prove a bound.

## Optimizing real code with a proof
quaerens reads and writes only its own program language (guide 5.12), never C, Python or any other real language. The translation in both directions is yours, and you check it by running:
1. Write the function in the quaerens language, with its specification, and ask it to improve or verify it (mode program: `\mathbf{improve}`, `\mathbf{cost}`, a triple). Its verdict is about that version, in its cost model.
2. Write the improved version back in the project's language yourself, keeping its types: integer widths, overflow, floating point.
3. Build the old and the new version and run both on the same inputs: the edge cases, random inputs and large ones. Compare the outputs exactly. Any difference means your translation is wrong: fix it before going on.
4. If speed matters, measure it on the real program: several runs of each, alternating, with the median.
5. Report three things separately: what quaerens proved (on its version, in its model), what your runs showed (the translation, on the inputs tried), and what you measured (time, on this machine).
