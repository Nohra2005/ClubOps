# G02 freeze verification

**2026-12-05 · Blocked. G03 is no-go.** This preflight covered Git objects, source code and file availability in the worktree and primary checkout. It made no provider calls and changed no freeze artifacts. The remaining evidence needs to come from the authorized evaluation custodian.

## Public evidence

- [PR #389](https://github.com/Nohra2005/ClubOps/pull/389) identifies `70777c9ce6e1cf033eb93ebd206daf07930fd008` as the freeze merge. The [freeze record](../../eval/FROZEN.md) and [thresholds](../../eval/final-thresholds.md) are byte-identical in Git at that merge and the audited `origin/main`, `b208bfdb2d782d758bae4c799c2d11f1eb537590`. The merge pins the protocol documents. The executed planner revision still needs a run receipt.
- Both documents list the same six Running Club and nine ASME case IDs. Python 3.11 reproduced the nine ASME IDs with seed 503 and the 13 published candidate IDs in ascending order. The event CSVs and final key were unavailable for checking actual source order, matching case IDs and the dated POST amendment. The public synthetic CSV's Git bytes match its Freeze 2 digest. It is excluded from Freeze 3.
- The freeze-merge sources identify `planner-v31`, `rules-judge-v15`, `eval-plain-v1` and `eval-rulebook-v1`. Main still uses those labels after a planner code change. [PR #432](https://github.com/Nohra2005/ClubOps/pull/432) and [PR #433](https://github.com/Nohra2005/ClubOps/pull/433) document three original failures and reruns after the fix. The tracked results had no final table or attempt ledger at the audited revision. Retain original failures in the frozen cohort and label post-fix reruns with their own revision and cost.
- The protocol names Claude Haiku 5.5 and [D-90](../design-log.md) names OpenRouter. The checked-in runner takes the model ID, prices, reasoning effort and planner limits from runtime settings. The actual provider/model ID, settings, prompt digests and per-attempt revision are unverified. Source labels and defaults cannot establish the run configuration.

## Baselines and memory

All automated arms share the case's opening input. Full start builds it from event, date, venue, attendance, outside guests, sponsorship or prizes, money and partners. Short start supplies only the event and date. The runner keeps notes and answer labels out of the description. The executed start setting still needs verification.

| Arm | Information and tools in the checked-in runner | Budget and advantage |
|---|---|---|
| Existing workflow (manual, G01/G04) | Officer's ordinary paperwork, contacts and records, as observed | Human time and rework. Record actual access and outcomes in the workflow observation. |
| Checklist | Event input and deterministic OSA code and keyword checks | Zero model calls and model spend. One deterministic pass. |
| Plain model | One response using the event input and approval-code glossary | One logical model step, 1,200 output tokens, temperature 0 and a $0.05 configured cap. Provider retries still need accounting. |
| Rulebook model | Same as plain with rule statements pasted into the prompt | Same model and one-step settings as plain. Rules add domain information. The runner loads all 27 entries in the tracked rulebook, while the frozen protocol specifies 25. Identify the exact 25 and their prompt bytes from the run receipt. |
| ClubOps | Same opening input with the rulebook, planner tools, optional earlier-event club facts and simulated follow-ups. Full start repeats the description. Short start can reveal details absent from the opening input. | Same named model, iterative calls and a $0.05 plan cap per protocol. Tools, club facts and answers give it more information and steps than the one-call baselines. Verify the actual step limit and continuation settings. The checked-in short-start continuation can grant an additional allowance. |

The [legacy runner](../../scripts/eval_plans.py) reads approval labels from the event CSV. Verify that the executed scoring input joined the amended key by ID and withheld labels from all model and simulator inputs. The [legacy scorer](../../src/clubops/evaluation/plans.py) tracks direct codes and uncertainties separately. Its code rows and aggregate timing cannot establish approvability, quote or question grounding, blocking and extra rows, or per-attempt latency. Its planner exception branch can lose spend already incurred. G03 needs scoring receipts and complete attempt records for these measures.

The legacy `facts_before` drops tagged facts with an unknown source date or a source on or after the target event date. It accepts untagged facts. The CLI builds its date map from already selected cases and uses one `eval-club` with one optional facts file. A combined `--only` run can lose legitimate timeline entries, and one facts file can carry one club's knowledge into another club's case. The ASME onboarding leak-check table is blank. Verify per-club timelines and the memory supplied to each attempt, including whether every club fact has a strictly earlier source event in that club. Account for untagged facts, unknown or imputed dates, and any ASME onboarding material used. Keep event content, fact text and labels private.

## Reproduce the read-only checks

Run from the repository root. The script hashes raw Git blobs so checkout line-ending conversion cannot alter the public digest.

```powershell
@'
import hashlib, json, random, subprocess

freeze = '70777c9ce6e1cf033eb93ebd206daf07930fd008'
audit = 'b208bfdb2d782d758bae4c799c2d11f1eb537590'
paths = ('eval/FROZEN.md', 'eval/final-thresholds.md',
         'data/rulebook/aub-rules.json', 'eval/synthetic-events.csv')
for path in paths:
    original, checked = (subprocess.check_output(['git', 'show', f'{ref}:{path}'])
                         for ref in (freeze, audit))
    print(path, hashlib.sha256(original).hexdigest(), original == checked)
    if path == 'data/rulebook/aub-rules.json':
        print('Rulebook entries', len(json.loads(original)))
candidates = [f'A{i:02d}' for i in range(1, 16) if i not in (8, 11)]
print('ASME draw', sorted(random.Random(503).sample(candidates, 9)))
'@ | python -
git diff --stat 70777c9c b208bfdb -- src/clubops/agent scripts/eval_plans.py src/clubops/evaluation/plans.py
git grep -n -E '^(PROMPT_VERSION|PLAIN_VERSION|RULEBOOK_VERSION) =' 70777c9c -- src/clubops/agent/planner.py src/clubops/agent/rules_judge.py src/clubops/evaluation/plans.py
```

| Public artifact | SHA-256 of Git bytes at both revisions |
|---|---|
| `eval/FROZEN.md` | `6e09df439083764c68579c21a243b0cc6957225ac4ab2bfd994b1de801e87568` |
| `eval/final-thresholds.md` | `ce89ef3dafe07a98efa59f1f867c6f2c67d4cefca8cdbcaeee709a0275f5bb9c` |
| `data/rulebook/aub-rules.json` | `d6d4131206db0b57f3b7d3333a96eb86fd5ff52a45e10e8901f88e6dfd6d752e` |
| `eval/synthetic-events.csv` | `bcec66154ec2dbafcd65af0e2a9e46828c5cdab11e4cd681c4372f4432a84006` |

The private key, both event CSVs, amended Running Club facts CSV and approval code key had no matches at the documented local paths or under `data/private/` and `data/raw/` in either checkout. This is a local availability result. An authorized custodian can run this byte check with `$G02PrivateRoot` set to an ignored input directory containing the files in the layout below. The expected hashes are already published in the freeze record. The script reports only each published file name and its match status. Use the original bytes, including line endings.

```powershell
$freeze = git show 70777c9ce6e1cf033eb93ebd206daf07930fd008:eval/FROZEN.md
if ($LASTEXITCODE -ne 0) { throw 'Unable to read the frozen hash register' }
$inputs = @('final-key.csv', 'd5/d5-events.csv', 'd5/facts-learned.csv',
            'd5/approval-codes.md', 'asme/asme-events.csv')
foreach ($name in $inputs) {
    $rowPrefix = '| `' + (Split-Path $name -Leaf) + '`'
    $row = $freeze | Where-Object { $_.StartsWith($rowPrefix) } | Select-Object -Last 1
    $digests = [regex]::Matches([string]$row, '[a-f0-9]{64}')
    if ($digests.Count -eq 0) { throw "Missing frozen digest for $name" }
    $expected = $digests[$digests.Count - 1].Value
    try {
        $inputFile = Join-Path $G02PrivateRoot $name -ErrorAction Stop
        $actual = (Get-FileHash -LiteralPath $inputFile -Algorithm SHA256 -ErrorAction Stop).Hash
        $status = if ($actual -eq $expected) { 'MATCH' } else { 'MISMATCH' }
    } catch {
        $status = 'UNAVAILABLE'
    }
    "$name $status"
}
```

## What the thresholds protect

- Mean usability of at least 12/15 and a floor of 11/15 per repeat measure how often an officer gets a usable plan, including on a weaker repeat. Zero crashes or unapprovable plans in 45 limits the need to restart or finish outside the app.
- At least 90% approval catch, at most one unflagged miss per repeat and recall at least as high as the rulebook baseline protect against missed approvals. A focused question gives the officer a next action. Report questions and direct catches separately so their workload is visible.
- At most one wrong or extra row per event on average limits avoidable paperwork. The per-plan usability rule excludes blocking mistakes, and a quote or question on each row gives officers a way to check why it belongs.
- The $0.05 hard cap, $0.03 mean cost per plan and $0.04 limit per usable plan bound operating cost. Cost per usable plan includes spend on failed attempts.

## G03 decision

**No-go.** Verify the following before using or running a comparison as Freeze 3.

1. Obtain authorized input access or a custodian's sanitized receipt. Verify the original byte hashes, unique matches to the 15 published IDs, the amended key joined to the correct cases, and per-club earlier-event memory without label leakage.
2. Recover the original run record. Verify the planner and evaluator revisions, prompt digests and versions, provider/model ID and pricing, start mode, tools, exact 25-rule baseline and plan cap including continuations.
3. Verify complete original attempt accounting, including failures, per-attempt cost and timing and the receipts needed for each frozen threshold. Use the original cohort for the frozen comparison and report post-fix reruns separately. If required evidence remains unavailable or contradicts the protocol, keep G03 blocked and record the evaluation owner's decision. Preserve the original evidence.
