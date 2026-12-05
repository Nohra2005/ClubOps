# Frozen test sets

The test sets were written and frozen **before** the planner (T-14) and chatbot (T-17) were built, so they could not be tuned to the system (eval/README.md, rule 1). The files hold real club data and stay private (`data/private/d5/`, project `clubops-raw/eval/`); only their hashes are here. Any later change to a file changes its hash and must be recorded below as a new, dated entry with the reason.

## Freeze 1: Running Club (2026-10-22)

Labelled by Tatiana Nohra (president). Held-out split: random, seed 503; held-out items are run only for the final report.

| File | Items | Held out | SHA-256 |
|---|---|---|---|
| `d5-events.csv` | 19 past events (2 dropped) | E06, E07, E08, E13, E17, E19 | `b0249b4093d960b88b45e9893d2f54ddebd2f84e10dfb30a3387c18a3a0e4421` |
| `chatbot-questions.csv` | 42 questions (12 'not sure') | Q02, Q03, Q06, Q08, Q09, Q21, Q25, Q27, Q28, Q30, Q36, Q40, Q41 | `9a18c8777e0150ecba4ac4e33d78b477eec3d5bd34f879f86bbf052f5624a47e` |
| `learning-test.csv` | 10 fact/question pairs | L06, L08, L09 | `7a0aa5777ff4b9a62d666102549f840e9ff27ae3cc36eec364c688bb580a7f3a` |
| `facts-learned.csv` | facts stated by the president, each tagged with its source event | — | `64f461674683c4a676433b1ecf801164dde3e1befbcb91b2797205faa89a2a49` |
| `approval-codes.md` | approval code key | — | `e6d32f0ba65a3bb64e6d1e632295dfaf6967a4048fa2ace1b0e172cab767dab3` |

No leakage: when ClubOps plans a test event, it only knows facts tagged with earlier events (`learned_from_event`) and the AUB documents.

### Amendment to Freeze 1 (2026-11-25)

Tatiana removed one fact and its question because she cannot confirm that "the AUB pool is free for all AUB students" holds for events: fact F30 in `facts-learned.csv` and question Q14 in `chatbot-questions.csv`. No other ID was renumbered, and Q14 was not a held-out item. The first live run (13 of 41 counted, results/chatbot-evaluation.md) was made before this change and still includes Q14; it stays as the reported baseline.

| File | Items after | Old SHA-256 | New SHA-256 |
|---|---|---|---|
| `chatbot-questions.csv` | 41 questions | `9a18c8777e0150ecba4ac4e33d78b477eec3d5bd34f879f86bbf052f5624a47e` | `bc880d81240cb677fabd0d36574df81a5baed554cf0e7492715243168ac33473` |
| `facts-learned.csv` | 34 facts (F30 removed) | `64f461674683c4a676433b1ecf801164dde3e1befbcb91b2797205faa89a2a49` | `f96060bcbd673841c00b0e60b23af8b43d21c60be722763529de15819c4a9c7f` |

## Freeze 2: other clubs and made-up events (2026-11-04)

All items are held out: none were used while building ClubOps. Frozen before the generalization run (D-50).

| File | Items | Labelled by | SHA-256 |
|---|---|---|---|
| `asme-events.csv` (private, `data/private/asme/`) | 13 past ASME events (A08 and A11 dropped: not remembered) | ASME president (Alexis), correcting a written guess; unedited items kept as guessed, as he asked | `2ec3798e5618cd2d7f3db2c1370dac665caf23a8998ea6486ee71746fb9cd018` |
| `eval/synthetic-events.csv` (public, synthetic) | 10 made-up events, one per event type the Running Club never ran | Joey (J-14), checked and corrected by Tatiana (S06, S07, S08) | `bcec66154ec2dbafcd65af0e2a9e46828c5cdab11e4cd681c4372f4432a84006` |

Finding while labelling: ASME spent over $200 twice (A01, A07) without the members' vote our rulebook asks for, and OSA still approved. The labels record what really happened.

## Freeze 3: final evaluation, 15 held-out events (2026-12-04)

Thresholds, event list and rules are in [`final-thresholds.md`](final-thresholds.md). Written before any final run. The planner commit and model are recorded at run time and may not change after this freeze.

| File | Items | Held out | SHA-256 |
|---|---|---|---|
| `final-key.csv` (private, project files `eval/`) | 15 events: E06, E07, E08, E13, E17, E19, A01, A02, A03, A04, A05, A06, A07, A13, A15 | all | `f715c3af95c5713549f0cb61345a3e81c3f4bf966b9d21b147759ec77fc90a90` |

Key amendment before the freeze (D-188 recheck, Tatiana 4 Dec): POST removed from E13, A02, A13 and A15; kept on E06, E19, A01, A03, A04, A07. The older Freeze 1 and 2 hashes above are unchanged (they cover the earlier files); this key is a new file taken from them with those four edits.

## ASME onboarding leak check (T-44, to fill on the onboarding day)

ASME starts empty and its president answers the setup interview (D-103) on 18 or 19 November 2026. Its 13 test events are in Freeze 2 above.

| Check | Result |
|---|---|
| Date of the setup interview | _to fill_ |
| Interview answers name any of the 13 test events (A01-A15) or their outcomes? | _to fill: list question numbers, or "none"_ |
| An answer gives away a labelled approval or deadline for a test event? If yes, that answer is removed before the run | _to fill_ |
| Cards approved / rejected / edited by the president, reviewed like a busy president (no special care) | _to fill: counts only_ |
| Answers and cards kept in `data/private/asme/` (never in Git) | _to fill_ |

## Freeze 4: public synthetic held-out set, 10 events (2026-12-05)

Replaces Freeze 3 as the final planning evaluation: the planner was changed after held-out failures (F-730, D-413, commit `96654d8d`) and no Freeze 3 outputs are published ([limitations](../docs/limitations.md#evaluation)). All 10 events are held out. Made-up data only, so the files are public and the same inputs can be rerun.

Events and key written by an AI assistant (Claude Sonnet 5.5, for Joey) from the public rules, without seeing the planner or its prompts; reviewed before merge by another session of the same model and by Codex; **not checked by any person** ([what was read](heldout-v4-protocol.md#8-bias-checks-and-what-the-labeller-saw)). Frozen before any paid run. Thresholds and rules are in [`heldout-v4-protocol.md`](heldout-v4-protocol.md). The planner commit and model are recorded at run time.

| File | Items | Held out | SHA-256 |
|---|---|---|---|
| `eval/heldout-v4-events.csv` (public, synthetic; holds the scored key) | 10 events V01-V10, 86 required codes | all | `9f14abee72ee7b8136e31567a8d64dc5a9861b247dd0be0072bc674d656c2312` |
| `eval/heldout-v4-rationale.md` (the key's rationale and debatable pairs) | 10 events | all | `ba8f582580d32c19d7c0600926b274a9d3e5fb0d6fbd08c70f76eba0ca04e2ab` |
| `eval/heldout-v4-protocol.md` (pre-registration) | 1 | - | `53f22891d4e2756bfac10ecb9a3a02f7615fd12e6478ad05c5fe820ca8fbb81d` |

Hashes are of the Git blobs (LF line endings), the same method as Freeze 2: `git cat-file blob HEAD:eval/heldout-v4-events.csv | sha256sum`. **CRLF caveat:** a Windows checkout with `core.autocrlf=true` holds CRLF bytes, so hashing the file on disk gives a different value (for the CSV `3304c029f6996466caf52adbb4f33a27d8957d4059f3e7cbf2256f3bcda830b9`). `eval_plans.py --track` tags the file as on disk (first 16 characters), so on Windows its `events_sha` is `3304c029f6996466`, on Linux `9f14abee72ee7b81`.

### Amendment to Freeze 4 before merge (2026-12-05, no paid run yet)

The AI second label review ([protocol §8](heldout-v4-protocol.md#8-bias-checks-and-what-the-labeller-saw)) added one debatable pair (V06 `MAJOR`) and recorded itself; it also named the model and clarified the run steps in the protocol. The events file and its key did not change. The table above holds the current hashes after both reviews.

| File | Hash before the review | Hash after |
|---|---|---|
| `eval/heldout-v4-rationale.md` | `50813a68a0b9f56895f5b59e3e8ce7373eb8b35300c1e4bf66ef199931b927bf` | `3a76a092804e951106906ac4f841181cc3cda016c47b61be5d8122108ef7977d` |
| `eval/heldout-v4-protocol.md` | `d055489355df1b3aad494c4ee3372881fbf502c645d8ca5576b4706a59a87f0a` | `2d22281b7871f09b690f5e0c581b56ec87c44d78774bb6e71305fd2feb57ffd4` |

### Codex review amendment (2026-12-05, before any paid run)

Codex retained the scored key and thresholds, adjusted the sensitivity list, and recorded the public-source cross-check.

| File | Hash before Codex review | Hash after |
|---|---|---|
| `eval/heldout-v4-rationale.md` | `3a76a092804e951106906ac4f841181cc3cda016c47b61be5d8122108ef7977d` | `ba8f582580d32c19d7c0600926b274a9d3e5fb0d6fbd08c70f76eba0ca04e2ab` |
| `eval/heldout-v4-protocol.md` | `2d22281b7871f09b690f5e0c581b56ec87c44d78774bb6e71305fd2feb57ffd4` | `53f22891d4e2756bfac10ecb9a3a02f7615fd12e6478ad05c5fe820ca8fbb81d` |
