---
description: Run the right tests for a given change
---

# Run Tests Workflow

Run the right tests for a given change. The user will specify what changed or what they want to verify.

---

## Step 1: Identify what changed

Determine the scope of changes:
- **Specific file(s)** — run tests for those files
- **Specific feature/module** — run module-level tests
- **Ticket changes** — run all tests related to the ticket's scope
- **Full suite** — run everything

---

## Step 2: Detect the test stack

Detect the project's build/test tooling from its manifest before running anything. Prefer the repo's documented test command (`AGENTS.md`, `README.md`, CI workflow) over defaults.

| Manifest | Stack | Default command |
|---|---|---|
| `pom.xml` | Java (Maven) | `mvn test` (module: `mvn -pl <module> test`) |
| `build.gradle`/`build.gradle.kts` | Java/Kotlin (Gradle) | `./gradlew test` |
| `package.json` | JS/TS | `npm test` / `pnpm test` / `yarn test` (match the lockfile) |
| `pytest.ini`, `pyproject.toml`, `setup.cfg`, `requirements*.txt` | Python | `pytest` |
| `template.yaml` + `tests/` | AWS SAM | project's documented test command, usually `pytest` or `npm test` |

---

## Step 3: Run the appropriate tests

Examples per stack (run from repo root unless the project documents another entry point):

### All tests (default)
```bash
mvn test          # Maven
pytest            # Python
npm test          # Node
```

### Single test file / class / method
```bash
# Maven
mvn test -Dtest=ClassName
mvn test -Dtest='ClassName#methodName'

# pytest
pytest path/to/test_file.py -v
pytest path/to/test_file.py::TestClassName::test_case_name -v

# Node (jest/vitest)
npm test -- path/to/file.test.ts
npm test -- -t "test name"
```

### With coverage
```bash
mvn verify                                   # Maven (JaCoCo/Clover when configured)
pytest --cov=src --cov-report=term-missing   # Python
npm test -- --coverage                       # Node
```

---

## Step 4: Which tests to run for a given change

| Changed area | Tests to run |
|---|---|
| One source file | The closest matching test file or module tests |
| Shared constants or core utilities | All dependent tests, often module-wide or suite-wide |
| Test fixtures, bootstrap, or global config | Full suite for the detected stack |
| New feature touching multiple modules | Module-level tests first, then broader suite |

---

## Step 5: Verify results

- **All tests must pass** before proceeding.
- If a test fails, diagnose the root cause and fix before continuing. If it also fails on main, fix it in its own MR (`skills/ticket-review/references/lessons-from-review-comments.md` › A test is red on your MR).
- Re-run after every fix to confirm.
- In a cloud sandbox a pass is partial (registries may return 403, the toolchain may lag the target versions): run the definitive suite on the user's machine and log each step's name, exit code and toolchain versions as evidence. (sig: env-constraint/sandbox-egress-blocks-registries)

### Multi-module build: did your module's tests run?
- By default a Maven multi-module build stops at the first module that fails, and the later modules are reported as `SKIPPED`: their tests never ran. "Only module A fails" then says nothing about module B.
- Read the reactor summary, and confirm that the module you care about shows a test count of its own.
- If it was skipped, run it separately (`mvn test -pl <module> -am`). When a module it depends on is the one with failing tests, add `-Dmaven.test.failure.ignore=true` and read the test reports, because the build then ends green despite failures.

### Green job with a failed test in its JUnit report
- A CI job can end with success while its JUnit report holds a failed test, for example when the script ignores the runner's exit code or a later command replaces it. Read the failure and error counts in the report, not only the job status.
- Run that test on a clean checkout of the base branch before blaming the change, and report the job's masking as its own problem.

### Green build, but the integration tests skipped themselves
- Integration tests that need an emulator, a container or a local service are often written to skip themselves when it is missing. The Maven build is still green, although none of those tests ran.
- Read the skip count in the test reports (`Tests run: N, ... Skipped: N`) and the skip reasons before trusting the result. If the tests you rely on were skipped, start the missing service and run them again, or report them as not run.

### An old job shows zero tests: copy the totals on the day of the run
CI test reports expire. When a run is evidence for a ticket, write its totals, commit, link and date down now (`skills/ticket-review/references/acceptance-criteria-evidence.md` › Copy the test totals when the pipeline runs).

### Failure classification
- Separate the product verdict from the environment or harness verdict in the final report.
- If scenario assertions pass and cleanup or teardown fails later, report the behavioral proof and the cleanup blocker separately.
- If a shared setup step such as a global `before all` fails before scenarios execute, report the run as environment-blocked, not feature-failed.

---

## Troubleshooting

### Import/classpath errors (`ModuleNotFoundError`, `NoClassDefFoundError`, `Cannot find module`)
- Verify the repo’s test bootstrap is being loaded correctly.
- Run from repo root unless the project explicitly documents another entry point.
- For Maven multi-module builds, `mvn install -pl <dependency-module>` may be required before testing a downstream module.

### Missing env vars (`KeyError` on import)
- Ensure test fixtures or env setup run before application imports.
- Provide the minimum required test configuration documented by the project.

### External dependencies not mocked or stubbed
- Verify the project’s mocking or fixture pattern is active for SDK clients, databases, queues, or HTTP calls.
- Reset shared module-level state between tests when the code caches clients or configuration.

## Known pitfalls

- Run the tests of a script that guards against hostile input (deeply nested JSON) on the newest interpreter as well as the oldest supported one, and do not trust a green run on one version: the run-retrospective nesting guard waits for `RecursionError` and three of its tests failed on a newer Python while passing on an older one; the cause is not yet known and the explicit-depth fix is untested.
- Take validation evidence from one clean run: a transcript that two runs wrote into at the same time is void even when every line says PASS (one echo printing two results on one line is the sign). In one case, stopping a harness by killing its wrapper left the child script running as an orphan: look for the child by its own name before re-running (a `pkill` pattern with a folder prefix does not match a script started as `./name.sh`), then start exactly one run and write start and end lines with times into the capture.
- Before quoting a generated metric (coverage threshold, mutation score, architecture check) from a gate bound to a late build phase, confirm that the gate's goal or task appears in that run's output and that the report file is not older than the run: an earlier failed phase skips the gate, and in one case a threshold was reported as met from a failed build's three-hour-old leftover report, a right number with no evidence behind it. When a flag such as ignore-test-failures lets the build reach the gate, its success line proves the gate passed and proves nothing about the tests, so never cite it as a clean suite.
- When a run exits non-zero, name the reason before reporting anything about it: a build can show every test passing and still fail because formatters, linters, coverage gates or architecture rules are bound into the same phase, so test totals are not job status. Say which check failed and that no job completed; treat a series of non-zero exits with zero test failures as a structural failure after the tests, and treat an acceptance criterion of "run the job as the pipeline runs it" as unmet until one run completes green end to end.
- Have every evidence script write the exact revision, the branch, the full command and a timestamp as its first log lines, and keep the working copy that produced the log until the evidence is filed; prefer evidence that survives cleanup, and prefer a structural argument over a captured run where one exists, because it does not decay. In one case a log meant to show failures predate a change, produced on the unmodified mainline in a throwaway working copy that was then deleted, carried no revision, branch or command, so an independent reviewer correctly marked the claim unverifiable; the durable proof was that the diff against the mainline touched only files unrelated to the failing assertions, so the failing tests read byte-identical inputs on both sides.
- When local evidence comes from replaying a pipeline job's script lines by hand, treat the job definition as an input: after every rebase, diff the pipeline configuration over the range the rebase brought in, not only the source files, because a job can be deleted, its test selection narrowed or widened, its setup steps replaced or its allowed skips removed without touching the files under change. If the job that owned a test under change moved or disappeared, re-take that evidence under the new owning job (possibly a heavier run), and compare the job's current test-selection and setup lines with the recipe the local runner script encodes, treating any difference as evidence invalidation.
- When a long test run yields to other work on a shared machine, yield only to jobs that really interfere (other test runs on the same ports, or anything that would distort timing tests), and re-check the guard on every poll so that changing the guard script takes effect without restarting the waiting run: in one case a runner that also waited on an unrelated background indexer stalled for hours.
- Run a coverage measurement from a clean build: coverage agents that append to an existing data file (JaCoCo's `jacoco.exec` is one) merge the new run into the old, so a measurement without `clean` reports figures from several runs together. In one case the mainline showed 168 of 168 branches covered without `clean` and 137 of 168 after it; only the clean figure is evidence.
- Tie every result to the exact commit that ran, and do not amend, rebase or check out on the branch while a run is in progress: the run then reads a mix of trees, and its log belongs to neither commit. If the branch moved during the run, run it again on the final SHA before citing it.
- Keep the machine awake during a long local run (`caffeinate` on macOS) and discard a run that spanned a sleep (a working rule, not reproduced here): time-sensitive backends can then fail with stale-timestamp or deadline errors that look like real failures.
- With Node's built-in test runner, set the reporter explicitly (`--test-reporter=tap`) when a script reads totals: the default reporter depends on the Node version and on whether output goes to a terminal, and the spec reporter's summary prints `ℹ pass N` instead of `# pass N`, so a grep for `# pass` can find nothing.
- A free lock file on a shared test machine does not mean the machine is idle: another session can start a run without taking the lock. Before starting a run, also look for running test processes by name (the suite script, the test runner, the build tool); when one belongs to someone else, stop your own start and wait for it to end, never stop theirs. In one case the lock was free while another session's suite script was still running without it; the agent stopped its own just-started script, waited for the other run to end, then started.

---

## Final Step — Self-improvement

Run the per-run retrospective (`workflows/run-retrospective.md`) before closing this workflow.
