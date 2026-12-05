# How to assess ClubOps

Start with the [two-hour walkthrough](PROFESSOR_WALKTHROUGH.md), guided by three short beginning/middle/end videos. Read the [submission report (PDF)](report/submission/report.pdf), its [LaTeX source/build instructions](report/submission/README.md), and the [ready-to-film scripts](demo/checkpoint-video-scripts.md). External video URLs, reviewer contact and the verified example event still need the team's final publication check.

## Start with the 55-point application review

The grading rubric supplied on 2 December scores 13 application criteria out of
5, then scales the raw total by 55/65. The instructor's 35 points, individual
10-point defense and engineering bonus are separate. The older percentage table
has been superseded. No score is guaranteed by this guide.

| Application criterion            | Evidence and outstanding check                                                                                 |
| -------------------------------- | -------------------------------------------------------------------------------------------------------------- |
| 1 User and workflow              | `docs/evidence.md`; T-64 must supply sourced workflow frequency or narrow the claim.                           |
| 2 Success and user value         | T-64 must freeze usable-plan and accepted-packet thresholds before held-out runs.                              |
| 3 Agentic design                 | `results/model-trial.md`; T-64 must pair a model decision with the simpler rulebook outcome.                   |
| 4 Baseline and test design       | `eval/FROZEN.md`, `eval/README.md`; final paired comparisons and information/budget accounting remain pending. |
| 5 Task completion                | C-53 local final-state replay below; officer acceptance and fresh-case denominators remain T-64.               |
| 6 Tools, state and interface     | C-53 tests the stale revision through browser, real API and SQLite, including user recovery.                   |
| 7 Traces and diagnosis           | C-53 sanitized state receipts below; model decision traces remain T-64.                                        |
| 8 Constraint and cost            | `report/host-planner-usage-2026-11.json`; dated operational metadata, not usable-packet cost or review time.   |
| 9 Failure handling               | C-53 stale recovery; J-28 separately verifies a successful external write with a lost acknowledgement.         |
| 10 Security and human control    | `tests/security/CORPUS.md`; J-28 supplies paired denied/legitimate action evidence.                            |
| 11 Error analysis and regression | `docs/failure-matrix.md`; final residual failure counts remain owner work.                                     |
| 12 Engineering quality           | CI plus C-53's real-interface regression; a test passing is not an independent reproduction.                   |
| 13 Reproducibility and report    | Key-free C-53 replay below; Joey's independent run and Tatiana's assembled report remain pending.              |

## C-53: stale approval and explicit recovery

C-54 extends this with a [measured synthetic reliability campaign](reliability/c54/campaign-report.md),
[attempt denominators and original failures](reliability/c54/results.md), and
[exact key-free reproduction commands](reliability/c54/README.md). It supports
criteria 6, 7, 9, 10, 11, 12 and 13 with interface/state evidence; it does not
replace T-64's semantic planner comparison or officer acceptance evidence.

The [dated recovery receipt](report/c53-recovery/verification.json) pins the tested
implementation SHA and records a clean local clone, four passing cases, and a
broken/restored UI check. This was run by the author?s assistant; independent
reproduction remains pending. Checkout that receipt?s SHA to reproduce its exact
code. The subsequent dependency lock refresh resolves newly reported advisories
and must receive fresh checks.

Run from a fresh checkout, with uv, Python 3.11 or 3.12 and Node 22.12+ installed.
No provider key, Google account, production data or Docker is needed. Ports 8001
and 5175 must be free. Commands use the checked-in lockfiles:

```sh
uv sync --locked
cd web
npm ci
npx playwright install chromium
# On Linux install browser OS dependencies too: npx playwright install --with-deps chromium
# POSIX shell:
PLAYWRIGHT_CHANNEL=bundled npm run test:e2e:live -- live-api.spec.ts --reporter=line
# PowerShell alternative:
# $env:PLAYWRIGHT_CHANNEL='bundled'
# npm.cmd run test:e2e:live -- live-api.spec.ts --reporter=line
```

Expected: four passed cases, two browser sizes for each of two tests. The first
plans and approves a synthetic event and verifies persistence after reload. The
C-53 test signs two independent cookie sessions into the same synthetic club.
Session B edits and rebuilds while A retains its old revision. A's approval must
return 409, preserve the exact event object, create zero local calendar items for
that event and leave the calendar-sync status unchanged. The UI disables the
stale approval and offers **Load latest revision**. The user reviews and explicitly
approves the current revision. Reload must retain that exact revision and task
list, with nonempty calendar items and no duplicate local item IDs.

The expected failure is a passing negative test: the old approval is rejected.
Use `-g C-53` to run only recovery. Receipts are saved in each test's directory
under `web/test-results/` as `c53-state-receipt.json`. They contain synthetic
revision/count/status facts and elapsed test time; they omit cookies and model
content. Elapsed time is diagnostic, with a 35-second per-test ceiling, not a
performance claim or comparison. Compare state exactly; environment-dependent
wall time need not match. Test IDs are the full test title plus desktop/phone.

Scope: this fixture uses real HTTP, SQLite and the planner with scripted model
responses. Google is unconfigured. Zero local calendar writes and unchanged sync
status do not establish exactly-once provider delivery; that is J-28. These are
engineering checks, not held-out evaluations, accepted-packet rates, officer
review time or an independent teammate reproduction.

### Operational metrics and limits

The receipt at `report/host-planner-usage-2026-11.json` was observed on
30 November: 9 recorded planner runs, 7 successes, 2 failures, total $0.0206742,
including failed spend, or $0.00295346 per successful recorded run. It has no
per-call latency or retry metric and no officer-acceptance denominator. The dated
`observability/live/production-check.json` supports monitoring setup at its
recorded observation; it does not establish today's live revision or new results.
C-53 scripted calls incur no provider charge and must not be mixed into paid
performance or usability results.

## Free local checks

Requires uv/Python 3.11, Node 22.12+ and the documented browser prerequisites. Docker
with Compose 2.24+ is needed only for the complete-app/container path. No production
credentials or private club data are needed for these checks.

```sh
uv sync --locked
make check
```

If Make is unavailable, the equivalent root gates are:

```sh
uv run ruff check src tests scripts
uv run ruff format --check src tests scripts
uv run mypy
uv run pytest --cov --cov-report=term-missing
uv run python scripts/export_schemas.py --check
uv run python scripts/tasks.py --check
```

Frontend checks run separately:

```sh
cd web
npm ci
npm run check
npm run test:e2e
npm run test:e2e:http
npm run test:e2e:live
```

See [web setup](README.md#checks) for Chrome/bundled Chromium selection. The demo
and intercepted HTTP suites use synthetic records. The live suite starts an actual
local API and SQLite with a scripted model and dev-only account; it does not call
a paid provider or test production Google consent. The suites have separate ports.
Never point these synthetic mutation tests at the production host.

From the root, export learning evidence to a new private/ignored output path:

```sh
uv run python scripts/eval_learning.py export --cases tests/fixtures/learning.synthetic.csv --as-of 2026-10-29 --model fake-model --dataset-kind synthetic --recordings tests/fixtures/learning-recordings --sheet output/grading-learning-review.csv
```

The last two columns must be blank. A human marks `learned` and `answer_ok` with
yes/partly/no; [the score command](LEARNING_EVALUATION.md#3-build-the-results-table-offline)
then counts ratings offline. Do not generate ratings to manufacture a passing
evaluation. Real sheets, source text and model recordings remain private. The
`make eval` target runs only the public part (checklist on synthetic events and a
synthetic learning replay); for private sets use each documented runner.

## Engineering bonus evidence

Monitoring update, 1 December: the [sanitized live receipt](observability/live/production-check.json)
records six authenticated Grafana panels, real-request ingestion within a minute,
and observer alert firing/recovery at revision `ccc6fda`. The
[operations guide](observability/live/README.md) documents privacy, private networking
and retention. This is dated acceptance, not verification of today's running image.
The report screenshot, detailed model producer metrics and outbound email alerts
are still absent. Use the receipt separately from the synthetic OTLP demonstration.

Page 5 offers up to +10% for demonstrated professional capability and impact,
not the presence of a particular tool. It lists examples and does not prescribe
a fixed number of weekly meetings. Evaluate only the supported practices:

| Practice                                | Inspect / reproduce                                                                                                                                                                                                | Evidence boundary                                                                                                                                        |
| --------------------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------ | -------------------------------------------------------------------------------------------------------------------------------------------------------- |
| Task ownership and reviewed delivery    | [TASKS](../TASKS.md), [Projects guide](PROJECT_BOARD.md), [native board readback](board/evidence/native-fields-2026-11-23.json), PR commits and reviews                                                            | Four Monday dates are owner-reported. Commit summaries are retrospective repository context, not attendance or contemporaneous decisions.                |
| Quality automation and contract drift   | The three workflow files above, root and web checks                                                                                                                                                                | Inspect the latest head's outcomes. Tests passing with replay do not establish model quality.                                                            |
| Reproducible deployment and persistence | [Compose](../docker-compose.yml), [Dockerfile](../Dockerfile), [persistence checker](scripts/check-compose-persistence.mjs), [host receipt](https://github.com/Nohra2005/ClubOps/pull/168#issuecomment-7189560351) | Local container replacement and a healthy deployed candidate are observed; backup restoration and end-to-end signed-in acceptance remain open.           |
| Observability and controlled evolution  | [OTLP demonstration](observability/README.md), scoped reporting tests, [model comparison](../results/model-trial.md)                                                                                               | Distinguish synthetic traces from real measurements and practice-set selection from final held-out evaluation.                                           |
| Evaluation automation / security        | [Learning tests](../tests/test_eval_learning.py), [security corpus](../tests/security/CORPUS.md), dependency audit job                                                                                             | Offline runner regressions are implemented; final model-quality/latency/cost/safety thresholds and measured security rates must have their own evidence. |

[ENGINEERING_EVIDENCE.md](ENGINEERING_EVIDENCE.md) preserves dated receipts and
remaining work. A waiver, a board iteration or an installed tool does not prove
independent review, a meeting outcome or production operation.

## Final review handoff

Before marking C-30 complete:

1. Tatiana links this guide near the top of the root README and reconciles the
   owner-maintained [rubric map](../docs/rubric-map.md) and [evidence ledger](../docs/evidence.md)
   with the final report. Suggested README text:

   ```markdown
   How to assess this project: [rubric, evidence and reproduction](web/GRADING_GUIDE.md).
   ```

2. Owners attach missing results and acceptance records, preserving the conditions
   and denominators. Keep unsupported claims as gaps rather than projected scores.
3. Run a genuinely fresh review against the submitted revision, using the original
   brief and no conversation context. Ask for each rubric item: claim, file/line,
   reproduction result, limitation and missing evidence. Record failures and fix
   them. This guide is not that review, and cannot certify its own completeness.

The last verified hosted candidate is `6749fb0`, distinct from merged main
`4722838`. PR #168, merged on 27 November, contains its label fixes and receipt. Cabinet
turnover (#170) has a server contract and implementation for #169 in J-35 (in review);
it is not a verified deployment or an evaluated handover benefit. Recheck PR/deployment state
before the final presentation.

C-72 update, 4 December: the [52-widget live receipt](observability/live/c72-production-check.json)
verifies six grouped sections, all 52 panel queries, inventory/report reads,
observer availability and authentication. No screenshot or permanent latency
improvement is claimed; the earlier alert test remains dated 1 December evidence.
