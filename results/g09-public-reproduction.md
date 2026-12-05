# G09 public planner reproduction receipt

Joey ran this on 2026-12-05 from a clean detached checkout of
`ff4ba4a4b4335bcde8268ad22d9ac1c1ea1e9830` (then `origin/main`). It covers one
public baseline case and two API checks on a separate synthetic event. G09 stays open.
The held-out comparison is still at no-go for G03.

## Run it

PowerShell on Windows, CPython 3.12.6, uv 0.12.22, and the pinned [uv lockfile](../uv.lock).
From an existing clone containing the revision:

```powershell
$revision = 'ff4ba4a4b4335bcde8268ad22d9ac1c1ea1e9830'
$checkout = Join-Path $env:TEMP ('g09-' + [guid]::NewGuid().ToString('N'))
git worktree add --detach $checkout $revision
Set-Location $checkout
git status --porcelain
uv sync --locked --python 3.12.6

Get-ChildItem Env:CLUBOPS_* | Remove-Item
$env:CLUBOPS_MODEL_MODE = 'replay'
$env:CLUBOPS_RECORDINGS_DIR = Join-Path $PWD 'empty-g09-recordings'
$env:CLUBOPS_TRACE_PATH = Join-Path $env:TEMP ('g09-trace-' + [guid]::NewGuid() + '.jsonl')
uv run --locked --offline python scripts/eval_plans.py --events eval/synthetic-events.csv --systems checklist clubops --only S02 --runs 1
uv run --locked --offline pytest -q tests/test_api.py::test_plan_then_approve_sends_the_tasks_to_the_calendar tests/test_api.py::test_an_old_rebuild_cannot_overwrite_a_newer_edit_or_answer
Get-Content -LiteralPath $env:CLUBOPS_TRACE_PATH
git status --porcelain
```

Use a disposable shell and a fresh checkout without a local `.env`. The initial lockfile
sync may fetch packages. The evaluation and tests run offline with no provider credentials,
private facts or tracking store. The evaluator uses full-start input, one run, checked-in
AUB rules, empty club memory, and default planner limits (60 steps and $0.05). The API
tests use a fixed clock (2026-10-01 09:00 UTC), temporary SQLite and a scripted planner
decision sequence in an in-process HTTP client.

## Expected and observed

- **Checklist, synthetic invited-speaker conference S02.** The label is
  `ADV GUEST IMPACT PROP ROOM SPEAK`. The checklist caught all six and added four
  false alarms (`NOBAN PRIZE SPON TICK`). Recall and found-or-flagged were both 1.00,
  precision 0.60, F1 0.75, with zero misses, flags, model calls, spend and errors.
  [Synthetic cases](../eval/synthetic-events.csv) · [Evaluator protocol](../eval/README.md)
- **Same-case ClubOps replay with an empty recording path.** The CLI printed one error,
  six misses and zero model calls or cost in the score row. The trace showed
  `plan-event`, `planner-v31`, `replayed: true`, `failed`, `not_found`, and zero
  tokens, retries and spend. The CLI exited successfully after tabulating the error.
  The six misses are scorer output for a failed replay. A same-case planner
  quality comparison requires matching recordings.
- **Plan → approve (scripted campus fun run).** The plan request returned 202. The run
  reached `done` and saved a current `planned` event. The OSA proposal task cited
  `kh-aub-proposal` with due date 2026-11-06. An invalid approval revision returned 409.
  Approval with the current revision returned 200 and `approved`. The local November
  calendar read returned the event and impact form. [API assertions](../tests/test_api.py)
- **Failure and recovery (F-370).** On that synthetic workflow, an older rebuild was
  waiting for an answer when the event date changed. A new rebuild with a new cabinet
  answer reached `done`. Answering the older run then produced `failed` with
  `event changed`. The event read still showed 2026-11-18 and SQLite held the newer
  run ID and only the new cabinet answer. Recovery is to reopen the current event and
  use its current rebuild. Both API tests passed.
  [Failure matrix](../docs/failure-matrix.md) · [API assertions](../tests/test_api.py)

Require exact agreement for counts, scores at the displayed precision, HTTP/run states,
dates, citations and persisted answers. Compare generated IDs by their relationships.
Report dates, trace timestamps and local latency vary with the clock and host. They
carry no performance or tolerance claim here.

The S02 CSV SHA-256 is `bcec66154ec2dbafcd65af0e2a9e46828c5cdab11e4cd681c4372f4432a84006`
for the Git blob, matching Freeze 2. Git for Windows with `core.autocrlf=true` produced
working-file hash `6f70ff72e3fe74d9eb3b43fe2741d55074445e8cc8ebab77adaf805213f0f6d8`.
Hash the raw blob for comparison (`git show HEAD:eval/synthetic-events.csv` read as
bytes, for example via Python `subprocess.check_output`). The pinned lockfile blob
SHA-256 is `d6bbbdedeade4e538fd75de0e761d51a8b73c968bc1f8bed63041e67dd91e76a`.
The API tests emitted a Starlette TestClient deprecation warning. An initial offline
dependency sync missed cached wheels. Restoring the same lockfile with package access
resolved setup, after which the reproduction ran offline with a clean tracked tree.

## Authorized private verification

Once G02 signs off and G03 publishes the comparison, an evaluator with dataset-owner
authorization can work in an isolated checkout of the recorded planner revision.
Verify the Freeze 3 key hash, case selection, earlier-event-only memory, prompt
versions, model, baseline inputs, and run settings against the signed-off manifest.
Obtain the 45 retained planner attempts (including failures) and matching baseline
artifacts through the owner's approved private storage. Start by rescoring the retained
outputs against the frozen key. Run offline replay only if matching recordings cover
the attempts being compared. Record any missing attempts or recordings as gaps.
Compare per-case decisions, run counts and threshold verdicts exactly, with published
rounding for aggregates. Use the original retained traces for cost and latency.
Keep inputs, recordings and raw traces in authorized private storage and publish only
approved anonymized results and discrepancies. [Freeze record](../eval/FROZEN.md) ·
[Final thresholds](../eval/final-thresholds.md) · [G02/G03/G09 checklist](../TASKS.md)
