"""Rebuild C-54 engineering tables from preserved, sanitized Playwright receipts.

Stdlib only. This does not run a planner or infer semantic/human acceptance.
"""

import json
import math
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parent


def read(name):
    return json.loads((ROOT / name).read_text(encoding="utf-8"))


def attempt_key(row):
    return row["case_id"], row["project"], row["repeat"]


def summarize(rows):
    counts = Counter(row["status"] for row in rows)
    durations = sorted(row["duration_ms"] for row in rows)
    if any(not isinstance(t, (int, float)) or not math.isfinite(t) or t < 0 for t in durations):
        raise ValueError("Invalid elapsed time")

    def percentile(p):
        return durations[max(0, math.ceil(p * len(durations)) - 1)] if durations else None

    by_case = {}
    for case in sorted({row["case_id"] for row in rows}):
        selected = [row for row in rows if row["case_id"] == case]
        by_case[case] = {"attempted": len(selected), "statuses": dict(Counter(r["status"] for r in selected))}
    return {
        "attempted": len(rows),
        "statuses": dict(counts),
        "passed": counts["passed"],
        "not_passed": len(rows) - counts["passed"],
        "local_test_wall_ms": {
            "p50_nearest_rank": percentile(0.5),
            "p95_nearest_rank": percentile(0.95),
            "max": max(durations, default=None),
        },
        "by_case": by_case,
    }


def build():
    catalog = read("batches.json")
    batches = {}
    documents = {}
    for entry in catalog["batches"]:
        doc = read("evidence/" + entry["file"])
        rows = doc["rows"]
        if len(rows) != entry["expected_attempts"]:
            raise ValueError(f"Unexpected denominator for {entry['file']}: {len(rows)}")
        keys = [attempt_key(r) for r in rows]
        if len(set(keys)) != len(keys):
            raise ValueError(f"Duplicate attempt identities in {entry['file']}")
        if any(r.get("retry") != 0 for r in rows):
            raise ValueError("Automatic retry present; update accounting explicitly")
        documents[entry["id"]] = doc
        batches[entry["id"]] = {
            **summarize(rows),
            "file": entry["file"],
            "classification": entry["classification"],
            "source_sha": doc["source_sha"],
            "source_dirty": doc.get("source_dirty"),
        }
    phases = {}
    phase_rows = {}
    for phase, selections in catalog["controlled_phases"].items():
        rows = []
        for selection in selections:
            chosen = documents[selection["batch"]]["rows"]
            if "include" in selection:
                chosen = [r for r in chosen if r["case_id"] in selection["include"]]
            if "exclude" in selection:
                chosen = [r for r in chosen if r["case_id"] not in selection["exclude"]]
            rows.extend(chosen)
        if len({attempt_key(r) for r in rows}) != len(rows):
            raise ValueError(f"Duplicate controlled attempt in {phase}")
        phase_rows[phase] = rows
        phases[phase] = summarize(rows)
    for before, after in [
        ("primary_before", "primary_after"),
        ("response_loss_before", "response_loss_after"),
        ("merge_rebuild_before", "merge_rebuild_after"),
    ]:
        if {attempt_key(r) for r in phase_rows[before]} != {attempt_key(r) for r in phase_rows[after]}:
            raise ValueError(f"Unmatched comparison: {before}, {after}")
    return {
        "version": 1,
        "unit": "one synthetic case x browser size x repeat; repetitions are not independent events",
        "raw_reported_attempts": sum(b["attempted"] for b in batches.values()),
        "provider_spend_ledger": read("spend-ledger.json"),
        "batches": batches,
        "controlled_phases": phases,
        "unavailable": [
            "semantic approval recall/precision",
            "silent rule misses and uncertainty accuracy",
            "officer-accepted packets",
            "human review time",
            "live model latency/tokens",
            "external Google delivery",
            "held-out final evaluation",
        ],
    }


def markdown(result):
    lines = [
        "# Generated C-54 engineering results",
        "",
        "Run `python web/reliability/c54/summarize.py` from the repository root.",
        "",
        "These are synthetic contract assertions. A pass does not establish a usable or officer-accepted plan.",
        "",
        "| Controlled phase | Attempts | Passed | Not passed | Local test p50 ms | p95 ms | Max ms |",
        "| --- | ---: | ---: | ---: | ---: | ---: | ---: |",
    ]
    for phase, values in result["controlled_phases"].items():
        t = values["local_test_wall_ms"]
        lines.append(
            f"| {phase} | {values['attempted']} | {values['passed']} | {values['not_passed']} | "
            f"{t['p50_nearest_rank']} | {t['p95_nearest_rank']} | {t['max']} |"
        )
    lines.extend(
        [
            "",
            "All local timings include browser interaction and deliberate fault injection; "
            "they are not provider latency or matched speed measurements.",
            "",
            "| Preserved batch | Attempts | Passed | Not passed | Classification |",
            "| --- | ---: | ---: | ---: | --- |",
        ]
    )
    for name, values in result["batches"].items():
        lines.append(
            f"| [{name}](evidence/{values['file']}) | {values['attempted']} | {values['passed']} | "
            f"{values['not_passed']} | {values['classification']} |"
        )
    lines.extend(
        [
            "",
            f"Total completed attempts in the preserved JSON batches: **{result['raw_reported_attempts']}**. "
            "Setup/interruption observations without JSON are listed separately in "
            "[harness diagnostics](harness-diagnostics.json).",
            "",
            "| Case | Before pass / attempts | After pass / attempts |",
            "| --- | ---: | ---: |",
        ]
    )
    for prefix in ("primary", "response_loss"):
        before = result["controlled_phases"][prefix + "_before"]["by_case"]
        after = result["controlled_phases"][prefix + "_after"]["by_case"]
        for case, b in before.items():
            a = after[case]
            lines.append(
                f"| {case} | {b['statuses'].get('passed', 0)} / {b['attempted']} | "
                f"{a['statuses'].get('passed', 0)} / {a['attempted']} |"
            )
    lines.extend(
        [
            "",
            "Actual provider spend: **$0 / $5**. Scripted fixture meter values are configuration, "
            "excluded from real spend. No held-out data, production mutations or external sends.",
            "",
            "Unavailable: " + "; ".join(result["unavailable"]) + ".",
            "",
        ]
    )
    return "\n".join(lines)


if __name__ == "__main__":
    result = build()
    (ROOT / "results.json").write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    (ROOT / "results.md").write_text(markdown(result), encoding="utf-8")
    print(f"Rebuilt {len(result['batches'])} batches; {result['raw_reported_attempts']} preserved attempts.")
