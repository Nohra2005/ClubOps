# Interface contracts

The course brief asks application projects to define, for every interface between major components, its **schemas, validation, authentication and error behavior**. This page states the rules every contract follows. The per-capability table is generated: [capabilities.md](capabilities.md). The JSON Schemas are in [`schemas/`](../schemas).

## 1. Schemas and validation

- Every contract is a Pydantic model extending `Contract`: **strict** (unknown fields rejected), **immutable**, whitespace-trimmed.
- Invariants live in the model, so an invalid object cannot exist. Examples: a verified item names its verifier; a known `Answer` cites at least one item; a `HandoverEntry` cites an item or a gap; `RuleApplication` gives exactly one verdict per rule in its snapshot; a `ProposedAction`'s hash matches its payload.
- Identifiers have fixed shapes: clubs `running-club`, members `m-…`, events `ev-…`, know-how `kh-…`; times on forms are `HH:MM` (24-hour).
- Model output is validated against the same contracts before anything downstream sees it. A schema failure is `MALFORMED_MODEL_OUTPUT`, which is retried and never passed on.

## 2. The envelope

Every capability returns `Result[T]`:

| Field | Meaning |
|---|---|
| `status` | `ok` (data present), `needs_input` (at least one blocking question), `failed` (an error, no data) |
| `data` | The output contract `T` |
| `issues` | Findings about the data (e.g. a 12-hour time). Not failures of the call |
| `questions` | What only a human can answer |
| `error` | Present only when `failed` |
| `degraded` | True when the declared fallback produced the data |
| `trace` | Metadata only: capability and version, prompt version, model, latency, tokens, cost, retries |

Expected failures never cross a capability boundary as exceptions.

## 3. Authentication and authorization

- Every call carries an `Actor`: member, club, roles, and whether the member is authenticated with an AUB account.
- The runner refuses a request if any `club_id` in it, at any depth (e.g. `spec.club_id`), differs from the actor's club. A test requires every request type to name its club; `verify` is the one exception, and the store checks the club itself.
- Capabilities marked *cabinet only* refuse unauthenticated users and ordinary members.
- AUB-wide rules can only be verified by a club president.
- Executing an action requires an approval from an authenticated member of the same club holding one of the action's approver roles, for the exact payload, before it expires, once (`capabilities/approve.py::authorize_execution`). The one route that executes an action today is plan approval: `approve-plan` sends the `plan_sha256` the page showed, and the gate refuses a plan that changed since (D-234). Approving the same plan twice is allowed (stable calendar ids).

## 4. Error behavior

| Code | Recovery | Example |
|---|---|---|
| `invalid_input` | ask a human | malformed request |
| `ambiguous_input` | ask a human | two dates for one event |
| `not_found` | fail | verifying a proposal that no longer exists |
| `not_authorized` | refuse | member tries to verify; approver from another club |
| `stale_input` | fail | plan built on an old event revision; payload edited after approval |
| `conflict` | ask a human | item id already exists; action already executed |
| `upstream_timeout`, `upstream_error`, `rate_limited` | retry (backoff, per policy) | model API trouble |
| `malformed_model_output` | retry | output breaks the schema |
| `injection_suspected` | refuse | source tries to instruct the agent |
| `budget_exceeded` | fallback | per-packet spend limit reached |
| `internal` | fail | a bug |

The mapping is `ERROR_BEHAVIOR` in `contracts/common.py`; the runner applies it.

## 5. Untrusted input and provenance

- `Untrusted` wraps anything from outside: chats, emails, interviews, event descriptions. Only capabilities marked *takes untrusted input* accept it, and they can only produce proposals or drafts.
- Values carry an `Origin`: `stated`, `retrieved`, `computed`, `inferred`, `default`. **Inferred values always need a human check.** We use origin instead of a 0–1 confidence score because model-reported confidence is not calibrated.
- Know-how carries `Support` (how many sources and events back it) for the same reason.

## 6. Versioning and change process

- `SCHEMA_VERSION` (currently 0.16.2) covers all contracts; each capability also has its own version.
- **Frozen** capabilities change only through a PR labelled `contract-change` that bumps the version, regenerates schemas (`make schemas`), updates tests, and is reviewed by the contracts owner. **Provisional** ones may change freely until their phase starts.
- While on 0.x: a breaking change bumps the minor version; a compatible addition bumps the patch.
- CI fails if `schemas/` or `capabilities.md` do not match the code.

## 7. Trace lines

A trace file is JSON lines, one club per file: `<data dir>/reports/<club>/traces.jsonl`. Calls made with no club bound (evaluation scripts) go to `CLUBOPS_TRACE_PATH`. One planner run is tied together by its `run_id` (D-240, 0.16.1). A line holds metadata only: names, counts, codes, times and costs, never a prompt, answer, query, question, fact value or step text (D-241).

**Model call** (`TraceMeta` plus `status` and `error`; no `event` key). One per `ModelClient.complete`:

| Field | Meaning |
|---|---|
| `trace_id`, `capability`, `capability_version`, `prompt_version`, `model` | which call |
| `started_at`, `latency_ms`, `tokens_in`, `tokens_out`, `cost_usd`, `retries`, `replayed` | what it took |
| `run_id` | the planner run it belongs to (planner and rule judge); `null` for chat, drafts, learning and setup; absent in lines written before 0.16.1 |
| `status`, `error` | `ok`, or `failed` with an `ErrorCode` |

**Planner lines** carry `event` (`contracts/agent.py`):

| `event` | Written | Fields besides `event`, `run_id`, `at` |
|---|---|---|
| `request` (`RequestTrace`) | a person starts a run, answers it, or continues it | `kind` (`start`, `answer`, `continue`), `spec_revision`, `input_chars` |
| `tool` (`ToolTrace`) | every planner step, including refused and failed ones | `step` (matches `AgentRun.steps[].n`), `tool`, `outcome` (`ok`, `question`, `held`, `refused`, `failed`), `reason` (fixed code of a refusal or held check), `error`, `args`, `result` (field names and counts only), `model_ms`, `tool_ms` |
| `run` (`RunTrace`) | the planner stops; again by the API if saving changed the outcome | `status`, `reason` (`stopped-by-error`, `event-changed`), `spec_revision`, `plan_revision`, `steps`, `failed_steps`, `steps_used`, `tasks`, `rules_applying`, `rules_uncertain`, `cost_usd` (the run's total so far), `latency_ms` (this request's planning) |

The last `run` line of a run is its final state. Readers skip lines with an `event` key when they count model calls, and accept model lines with or without `run_id`. Lines are in the order they were written; a model call's line is written when the call ends, before the step it led to.

```sh
python scripts/show_run.py <trace.jsonl>                    # the run written to last
python scripts/show_run.py <trace.jsonl> --run-id run-abc   # one run
python scripts/show_run.py <trace.jsonl> --list             # every run in the file
```

### Reading a failure, then retesting it

This output is from a **synthetic** run (scripted provider, no network): the provider drops the connection on the second step, and the person presses Try again. Times and sizes are shortened.

```text
Run run-example
request  start  event revision 1  66 characters of input
  model    plan-event ... ok  900 in/100 out  $0.0014  -> chose update-event
  step 1  update-event  OK
  model    plan-event ... FAILED (upstream_error)  2 retries
  step 2  reach-model  FAILED (upstream_error)
state    FAILED  event revision 2, no plan  2 steps (1 failed)
request  continue  event revision 2
  model    plan-event ... ok  -> chose search-memory
  step 3  search-memory  OK  result: found=False
  model    plan-event ... ok  -> chose check-rules
  model    apply-rules ... ok
  step 4  check-rules  OK  result: rules=1 applying=0 uncertain=1
  ...
  step 8  finish  OK  result: tasks=3 feasible=True
state    DONE  event revision 2, plan for revision 2  8 steps (1 failed)  3 tasks
Final state: done. 2 request(s) closed, 9 model call(s), 1 failed, 8 step(s).
```

The fault is located by the first `FAILED` line (the provider, after the client's retries; step 1's facts were kept). The retest is the second request in the same run. `tests/test_run_traces.py` reproduces this, and a run stopped by repeated refusals, with `uv run pytest tests/test_run_traces.py`.
