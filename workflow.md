# Quaerens single-session workflow

Use **one local Qwen process, one coding chat and one isolated checkout**.
Run the chat in the background with **524,288 tokens (512k)** and **xhigh**
reasoning effort. Work through one defect at a time. Astra handles design,
approvals, independent review and delivery. Qwen writes the tests and the
implementation in the same chat. No delegation, concurrent assignments or
branch merges are needed.

## 1. Start clean and establish the baseline

On a restart, stop the previous Qwen process and its notification listener.
Check for unsaved changes and unreviewed commits before retiring any scratch
directory. Preserve unique work, test evidence and the user's checkout.
Use a fresh session directory. Do not resume a stale conversation.

Astra reads [AGENTS.md](AGENTS.md) and the relevant [notation](INSTRUCTION.md),
inspects staged, unstaged and untracked files and reproduces the failure.
For the local audit, start with incorrect verdicts and certificate scope in
`local/HARDCODE.md`. Pick one independently testable contract with a positive
case, a negative control and a boundary. Record the original input and verdict.

Run the following blocks in the same Bash shell from the repository root.
This snapshot includes local edits. For a change outside Quaerens Math,
include the relevant sources, instructions and tests in the snapshot too.

```bash
set -euo pipefail
root=$(pwd -P)
run=$(mktemp -d)
work="$run/work"
mkdir -p "$work/quaerens/tests" "$run/sessions"
git status --porcelain --untracked-files=all > "$run/start.status"
git diff --cached --binary > "$run/start.staged"
cp AGENTS.md INSTRUCTION.md workflow.md "$work/"
cp quaerens/{main,checker}.c "$work/quaerens/"
cp quaerens/tests/{all_tests.c,all.tex} "$work/quaerens/tests/"
git init -q -b review "$work"
git -C "$work" add -- .
git -C "$work" commit -qm "Capture the Quaerens baseline"
base=$(git -C "$work" rev-parse HEAD)
printf '%s\n' "$base" > "$run/base"
printf 'Workspace %s\nBaseline %s\n' "$work" "$base"
```

Astra records the full baseline with section 4. A previous baseline is reusable
only with matching source and test contents, build settings, group list,
full log, standalone checker result and successful exit. Record its original
revision separately. Isolate any existing failure before attributing it to a
change.

## 2. Launch one private session

Use a managed background PTY with interactive input for scoped approvals.
Keep the user's Terminal closed. Run this command in the PTY with the
variables from section 1. Leave automatic shell approval off. Verify paths
before approving any command because shell tools can reach outside the checkout.

```bash
model=${Q4_MODEL:-"$HOME/models/Qwen4-35B-A3B-GGUF/UD-Q4_K_M/Qwen4-35B-A3B-UD-Q4_K_M-00001-of-00002.gguf"}
test -r "$model"
test -x "$root/qwen4/build/q4"
Q4_SESSION_DIR="$run/sessions" Q4_QUAERENS="$root/mathresearcher" \
  "$root/qwen4/build/q4" -m "$model" --agent --effort xhigh \
  --ctx 524288 --batch 2048 --cwd "$work" --no-web
```

Use `/help` to verify the effective context, effort, directory and web
setting. If the context was capped, report the actual value. The root
executable is a baseline reference. Test changes with binaries built from the
isolated checkout. For a bridge change, point the bridge at the candidate
bundle including its checker and notation guide.

## 3. Implement a regression first

Give Qwen a single concrete request. Supply exact symbol locations, the test
block and a short excerpt around the insertion point. Large files exceed
the search tool's size limit. Prefer a numbered read at the supplied location.
Start with the failing test in this turn. Avoid a separate exploration turn.

```text
Fix <one behavior> in this checkout only. Start by editing <test location>
and <fixture block>. Reproduce <input and expected outcome>. Preserve
<negative control> and <boundary>. Use <named functions and permitted files>.
Compile with -O0 and run <affected groups> against the original code. Show
the failure. Implement the general rule, run those groups again and commit
only this change and its tests. Follow
AGENTS.md. If the first edit is blocked, report the exact missing symbol or
constraint instead of repeating searches. Return the revision, changed files,
tests and results. Do not push or change the original checkout.
```

Use the same chat for corrections. If a smaller step is needed, stop after
the failing test and continue from that diff. When repeated reads yield no
edit, interrupt the current turn once, inspect the diff and give the precise
missing information. Avoid queuing copies of an active request.

While Qwen works, wait for an approval, blocker, completed turn, process exit
or user request. Use the PTY's output or completion notification. Avoid a
loop of status commands. Report progress from the diff and test logs. A
queued message or token count says nothing about whether a fix exists.

Follow the [build and test cycle](AGENTS.md#build-and-test-cycle). During
development use `-O0` and only the affected groups, including the direct
callers of shared code. Reuse the focused binary for fixture-only changes.
Reserve the full optimized run for the reviewed candidate.

For Math, register new groups in `quaerens/tests/all_tests.c` and put formal
fixtures in `quaerens/tests/all.tex`. Preserve prior assertions. For another
component, exercise its own real interface and regression suite as well.
Keep one English commit per complete goal inside the temporary repository.
Never stage the user's files.

## 4. Verify the exact revision

After focused tests and review, Astra runs this block from the supervising
shell with Qwen idle. Use it once per reviewed candidate and for a missing
baseline. Keep the clean
checkout unchanged during a run. The nine jobs belong to the C test launcher.
They do not start extra model sessions.

```bash
check_suite() (
  set -euo pipefail
  cd "$work"
  test -z "$(git status --porcelain --untracked-files=all)"
  revision=$(git rev-parse HEAD)
  logs=$(mktemp -d "$run/suite.XXXXXXXX")
  export TMPDIR="$logs"
  printf 'Commit %s\nLogs %s\n' "$revision" "$logs"
  printf '%s\n' "$revision" > "$logs/commit"
  cc -std=c11 -O2 -Wall -Wextra -Werror -o "$logs/tests" quaerens/tests/all_tests.c
  "$logs/tests" --list > "$logs/groups"
  "$logs/tests" --jobs 9 > "$logs/suite.log" 2>&1
  count=$(awk 'END {print NR}' "$logs/groups")
  test "$count" -gt 0
  tail -n 1 "$logs/suite.log"
  tail -n 1 "$logs/suite.log" | grep -q "^$count of $count tests passed in "
  grep -q '^=== build with -DCHECKER_ALONE: PASS$' "$logs/suite.log"
  test "$(git rev-parse HEAD)" = "$revision"
  test -z "$(git status --porcelain --untracked-files=all)"
  printf 'PASS %s\n' "$revision" | tee "$logs/result"
)
check_suite
```

Record the exit status and log path. Compare group names to the baseline.
Inspect the actual diff for meaningful test coverage. Missing evidence, a
failed check, a changed revision or an interrupted run leaves the candidate
**BLOCKED**. Return to the affected groups, reproduce optimization-specific
failures with `-O2` and repeat the full check on the corrected candidate.

## 5. Review and apply one verified change

Astra reads every changed line in context. Check the general rule, domain
conditions, deterministic budgets, language rules and checker independence.
Build `main.c` and `checker.c` separately. Use fresh seeds with the relevant
fuzz tools outside the repository. Test independent counterexamples and
damaged certificates. Compare the certified claim to the original input
and the printed result. Keep rejection distinct from inability to check.

After review, quit Qwen with `/quit`. Match the current revision, inputs
and build settings to the passing log from section 4. Repeat the full
check if any have changed. Run the following block
from the repository root for a change to existing regular files. Inspect
new paths, deletions and renames separately. On any mismatch, preserve the
user's edits and repeat verification after reconciliation.

```bash
candidate=$(git -C "$work" rev-parse HEAD)
test "$candidate" != "$base"
test -z "$(git -C "$work" status --porcelain --untracked-files=all)"
git -C "$work" diff --check "$base" "$candidate"
git -C "$work" diff --name-only -z "$base" "$candidate" > "$run/changed"
while IFS= read -r -d '' file; do
  test -f "$work/$file" && test ! -L "$work/$file" || exit 1
  test -f "$root/$file" && test ! -L "$root/$file" || exit 1
  git -C "$work" show "$base:$file" | cmp - "$root/$file"
done < "$run/changed"
git -C "$work" diff --binary "$base" "$candidate" > "$run/accepted.patch"
git -C "$root" apply --check "$run/accepted.patch"
git -C "$root" apply "$run/accepted.patch"
while IFS= read -r -d '' file; do
  cmp "$work/$file" "$root/$file"
done < "$run/changed"
git -C "$root" diff --cached --binary | cmp - "$run/start.staged"
```

When updating the local installation, keep the engine, checker and
`INSTRUCTION.md` together. Check the build beside `qwen4/build/q4` as
well as the repository root. The default Qwen4 build can leave an older
copy in place. Save the previous files before replacing them. Compare the
installed artifacts with the tested build, then repeat a positive and a
negative control through the selected bundle and check the certificates.
Record the resolved paths and hashes with the verification log.

Report the verified change, test totals, certificate results and remaining
limits in the user's language. Keep the evidence and remove only disposable
resources from this run. Start the next defect from the accepted state.
