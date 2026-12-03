"""Systematic live round: many synthetic events through the real API and the real model (not the final eval).

  uv run python scripts/live_round.py --start 0 --count 10 --ceiling 3.0        # one batch of 10
  uv run python scripts/live_round.py --dry --count 3                            # scripted model, no cost

Per event: plan -> mid-run questions -> "Before you approve" answers -> move the date -> rebuild -> approve.
Everything is written to output/live-round/results.jsonl (synthetic only). Re-running skips finished events.
It stops when the running cost reaches --ceiling. Flags are rule-of-thumb detectors; read the transcripts too.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from datetime import UTC, datetime, timedelta
from decimal import Decimal
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from fastapi.testclient import TestClient
from scripts.live_round_events import EVENTS, TEACH
from scripts.load_rulebook import load

from clubops.api.app import AnswerBody, ApiConfig, create_app
from clubops.api.security import MemberStore
from clubops.contracts.common import Role

OUT = Path("output/live-round")
NO_EDIT = False  # --no-edit: skip the date-edit-and-rebuild step once it is known to work
EMAIL = "round-president@example.com"
CLUB = "round-club"
H = {"X-Requested-With": "ClubOps"}
ANSWER_LIMIT = next(m.max_length for m in AnswerBody.model_fields["text"].metadata if hasattr(m, "max_length"))
POSTER = re.compile(r"poster|flyer", re.I)


def day(offset: int) -> str:
    d = datetime.now(UTC).date() + timedelta(days=offset)
    return f"{d.day} {d:%B %Y}"


def iso(offset: int) -> str:
    return (datetime.now(UTC).date() + timedelta(days=offset)).isoformat()


def make_client(dry: bool) -> TestClient:
    data = OUT / ("dry-data" if dry else "data")
    fresh = not data.exists()
    data.mkdir(parents=True, exist_ok=True)
    if fresh:
        load(data.resolve(), None)
        members = MemberStore(data.resolve())
        members.add(CLUB, "Round President", EMAIL, Role.PRESIDENT)
        members.close()
    config = ApiConfig(
        data.resolve(), "round-secret", dev_login=True, cookie_secure=False, daily_inbox=False, late_notes=False
    )
    if dry:
        from tests.test_api import PLAN, Scripts

        scripts = Scripts()
        scripts.queue = [PLAN for _ in range(200)]
        client = TestClient(create_app(config, scripts.factory()), headers=H)
    else:
        client = TestClient(create_app(config), headers=H)
    login = client.post("/api/auth/dev", json={"email": EMAIL})
    if login.status_code != 200:
        raise SystemExit(f"sign-in failed: {login.status_code} {login.text}")
    return client


def cost(client: TestClient) -> Decimal:
    return Decimal(str(client.get("/api/usage").json()["cost_usd"]))


def own_title(event: dict[str, Any]) -> str:
    """The title from the event's own opening words. "<Kind> for members" added an audience the event never said:
    "Training for members" turned A04's cabinet training into a members' workshop for the rule judge (F-636)."""
    return re.split(r" (?:on )?\{date\}| at \d| in \d|[.,:?]", event["text"])[0].strip()


def full_answer(event: dict[str, Any]) -> str:
    """One reply that settles every fact the model may ask about, from the event's own definition, so a question
    is never left unanswered by the test script itself (the first batch looped because of a fixed reply)."""
    f, own = event["facts"], event.get("own", set())
    # Never contradict the event's own text: a default start or type that differs made the model ask again.
    timed = re.search(r"\d\s*(?:am|pm)(?![a-z])|\d:\d\d|noon", event["text"], re.I)
    parts = [
        f"Title: {f['title'] if 'title' in own else own_title(event)}.",
        f"Type of event: {f['event_type'] if 'event_type' in own else event['kind']}.",
        *([f"It starts at {f['start']}."] if "start" in own or not timed else []),
        f"Venue: {f['venue']}.",
        f"Who can come: {f['audience']}.",
        f"Attendance: {f['expected_attendance']}.",
        f"Admission: {f['admission']}" + (f", {f['ticket_price']}." if "ticket" in f["admission"].lower() else "."),
        f"Costs: {f['funding']}.",
        f"Food and drinks: {f['has_catering']}"
        + (f" ({f['catering_items']})." if f["has_catering"].lower().startswith("yes") else "."),
        f"Materials: {f['needs_materials']}.",
    ]
    # An event with no day in its text (or only a deadline) gets one here: no plan can be made without it (D-307).
    if event.get("no_day"):
        pass  # never give a day: the event must still be saved, as "day not set" (F-626)
    elif event.get("split_start"):
        parts.insert(0, f"It is on {day(event['d'])}. It starts at {f['start']}.")  # F-625
    elif "{date}" not in event["text"] or "deadline" in event["text"]:
        parts.insert(0, f"It starts on {day(event['d'])} at {f['start']}.")
    parts.append(extras(event))
    reply = " ".join(parts)
    # Never cut: the 3 Dec batch cut T03's reply at 1000 characters, dropping "Posters: none" and "Filming: none",
    # and blamed the app for the open questions (F-634). An over-long reply stops the script with its event id.
    if len(reply) > ANSWER_LIMIT:
        raise SystemExit(f"{event['id']}: the reply is {len(reply)} characters, the answer limit is {ANSWER_LIMIT}")
    return reply


PHYSICAL = {"run", "sport", "hike", "trip", "yoga", "tournament", "training"}


def extras(event: dict[str, Any]) -> str:
    """What the president would also say when asked about posters, rooms, partners, prizes and safety, so rule
    questions get a real answer (batch 1's script left them unanswered). Event-specific `extra` wins."""
    if event["facts"].get("extra"):
        return event["facts"]["extra"]
    f, text = event["facts"], event["text"].lower()
    guests = "outside" in f["audience"].lower()
    out = [
        "Posters: yes, we will print a few A3 posters."
        if any(w in text for w in ("poster", "sign-up", "banner"))
        else "Posters or flyers: none, we only use WhatsApp and Instagram.",
        "Room: it is booked on AUB WebReserve."
        if "classroom" in f["venue"].lower() or "auditorium" in f["venue"].lower() or "hall" in f["venue"].lower()
        else "",
        "Outside guests: yes, one or more non-AUB people attend; we will send the guest list."
        if guests
        else "Outside guests: none.",
        "Partner clubs or companies: "
        + (
            "the partner named in the description."
            if any(w in text for w in ("joint", "collab", "sponsor", "partner", "society"))
            else "none."
        ),
        "Prizes: "
        + ("yes, as described." if any(w in text for w in ("prize", "trophies", "medals", "gift")) else "none."),
        "Safety: "
        + (
            "physical activity outdoors, a first-aid kit and a trained first-aider will be present."
            if event["kind"] in PHYSICAL
            else "no physical or safety risk, an ordinary indoor activity."
        ),
        "Filming or photos: none." if "photo" not in text else "Photos will be taken and shared.",
    ]
    return " ".join(x for x in out if x)


def run_to_end(client: TestClient, run_id: str, event: dict[str, Any], log: list[Any]) -> dict[str, Any]:
    run = client.get(f"/api/runs/{run_id}").json()
    for _ in range(5):
        if run["status"] != "waiting_for_user":
            break
        last = run["steps"][-1] if run.get("steps") else {}
        question = json.dumps(last)[:600]
        reply = full_answer(event)
        log.append({"midrun_question": question})
        run = client.post(f"/api/runs/{run_id}/answer", json={"text": reply}).json()
    return run


def one_event(  # noqa: PLR0915 (one linear scenario)
    client: TestClient, event: dict[str, Any]
) -> dict[str, Any]:
    rec: dict[str, Any] = {"id": event["id"], "kind": event["kind"], "log": [], "flags": []}
    log, flags = rec["log"], rec["flags"]
    before = cost(client)
    known = {e["event_id"] for e in client.get("/api/events").json()}
    text = event["text"].format(date=day(event["d"]))
    r = client.post("/api/events/plan", json={"description": text})
    rec["plan_status"] = r.status_code
    if r.status_code != 202:
        flags.append(f"plan-refused-{r.status_code}")
        return rec
    run = run_to_end(client, r.json()["run_id"], event, log)
    rec["run_status"], rec["steps"] = run["status"], run.get("steps_used")
    if run["status"] != "done":
        flags.append(f"run-{run['status']}")
        rec["run_error"] = json.dumps([*run.get("steps", [])[-2:], run.get("error")], default=str)[:900]
    created = [e for e in client.get("/api/events").json() if e["event_id"] not in known]
    if not created:
        flags.append("no-event-saved")
        rec["cost"] = float(cost(client) - before)
        return rec
    eid = created[0]["event_id"]
    rec["event_id"] = eid
    d = client.get(f"/api/events/{eid}").json()
    rec["first"] = snap(d)
    # no box any more (D-292): the planner asks in its chat; open items are "plan notes" and never block approval
    rec["plan_notes_first"] = d.get("plan_notes", [])
    asked = [json.loads(x["midrun_question"]).get("text", "") for x in log if "midrun_question" in x]
    rec["questions_asked_total"] = len(asked)
    if len(set(asked)) < len(asked):
        flags.append("same-question-asked-twice-in-chat")
    if d.get("plan_notes"):
        flags.append(f"open-after-answers:{len(d['plan_notes'])}")
    # edit the date and rebuild
    if event.get("edit") and (not NO_EDIT or event["id"] in {"T04", "T05"}):
        new = iso(event["edit"])
        f = d["fields"]
        p = client.patch(f"/api/events/{eid}", json={"fields": {**f, "date": new}})
        if p.status_code != 200:
            flags.append(f"edit-refused-{p.status_code}")
        else:
            rb = client.post(f"/api/events/{eid}/rebuild")
            run_to_end(client, rb.json()["run_id"], event, log)
            d = client.get(f"/api/events/{eid}").json()
            rec["after_edit"] = snap(d)
            if d["fields"]["date"] != new:
                flags.append("date-edit-lost")
            rec["plan_notes_after_edit"] = d.get("plan_notes", [])
            if len(d.get("plan_notes", [])) > len(rec["plan_notes_first"]):
                flags.append("more-open-items-after-date-edit")
    rec["final"] = snap(d)
    ap = client.post(f"/api/events/{eid}/approve-plan", json={"revision": d["revision"]})
    rec["approve_status"] = ap.status_code
    if ap.status_code != 200:
        flags.append(f"approve-refused-{ap.status_code}")
        rec["approve_error"] = ap.text[:300]
    flags.extend(detect(event, d))
    edit_proposal(client, eid, rec)
    rec["cost"] = float(cost(client) - before)
    return rec


def edit_proposal(client: TestClient, eid: str, rec: dict[str, Any]) -> None:
    """Type one answer on the Proposal tab (F-632): an empty or assumed row must come back as stated."""
    rows = client.get(f"/api/events/{eid}").json().get("proposal") or []
    row = next(
        (r for r in rows if r.get("editable") and not r.get("file") and r["origin"] in {"missing", "assumed"}), None
    )
    if row is None:
        return
    r = client.put(f"/api/events/{eid}/proposal/{row['field_id']}", json={"value": "Synthetic typed answer"})
    rec["proposal_edit"] = {"field_id": row["field_id"], "before": row, "status": r.status_code, "after": r.json()}
    if r.status_code != 200 or r.json().get("origin") != "stated":
        rec["flags"].append("proposal-edit-not-kept")


def rule_tasks(d: dict[str, Any]) -> list[dict[str, Any]]:
    """Rule approvals are tasks that carry a requirement_id (D-304)."""
    return [t for t in d["tasks"] if t.get("requirement_id")]


def snap(d: dict[str, Any]) -> dict[str, Any]:
    return {
        "fields": d["fields"],
        "revision": d["revision"],
        "approvals": [(t["title"], "too_late" if t.get("too_late") else t["state"], t["due"]) for t in rule_tasks(d)],
        "plan_notes": d.get("plan_notes", []),
        "warnings": [(w["name"], w["why"][:200]) for w in d["warnings"]],
        "not_needed": d.get("not_needed"),
        "tasks": [
            (t.get("title") or t.get("name"), t.get("due"), t.get("owner_role") or t.get("owner")) for t in d["tasks"]
        ],
        "answers": d["answers"],
        "proposal": d.get("proposal"),
    }


def detect(event: dict[str, Any], d: dict[str, Any]) -> list[str]:
    out: list[str] = []
    text = event["text"].lower()
    names = [t["title"] for t in rule_tasks(d)]
    if not d["tasks"]:
        out.append("no-tasks")
    titles = " ".join(str(t.get("title") or t.get("name")) for t in d["tasks"]).lower()
    for need in ("announce", "remind", "impact"):
        if need not in titles:
            out.append(f"missing-standard-task:{need}")
    if any(POSTER.search(n) for n in names) and not re.search(r"poster|flyer|banner|sign", text):
        out.append("poster-approval-without-posters")
    seen = names + [w["name"] for w in d["warnings"]]
    if ("outside" in text or "guest" in text) and not any(re.search(r"guest|speaker|outside", n, re.I) for n in seen):
        out.append("outside-guest-no-guest-approval")
    due_past = [t["title"] for t in rule_tasks(d) if t["due"] < datetime.now(UTC).date().isoformat()]
    if due_past:
        out.append("approval-deadline-in-the-past:" + ",".join(due_past)[:120])
    return out


def teach(client: TestClient, t: dict[str, Any]) -> dict[str, Any]:
    rec: dict[str, Any] = {"id": t["id"], "kind": "teach:" + t["kind"], "flags": [], "log": []}
    before = cost(client)
    r = client.post("/api/chat/teach", json={"text": t["text"]})
    rec["reply"] = r.json() if r.status_code == 200 else r.text[:300]
    if r.status_code != 200 or not r.json().get("review_id"):
        rec["flags"].append("teach-no-fact-found")
    else:
        cards = client.get("/api/review").json()
        rec["cards"] = [(c.get("type"), json.dumps(c)[:400]) for c in cards[-3:]]
        for c in cards:
            pid = c.get("proposal_id") or c.get("id")
            if pid:
                # keep ClubOps' preselected label when it has one (F-631); "event" only when it was unsure
                label = c.get("applies_to") or "event"
                x = client.post(f"/api/review/{pid}", json={"decision": "approve", "applies_to": label})
                rec["log"].append({"approve": pid, "guess": c.get("applies_to"), "status": x.status_code})
    rec["cost"] = float(cost(client) - before)
    return rec


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--start", type=int, default=0)
    ap.add_argument("--count", type=int, default=10)
    ap.add_argument("--ceiling", type=float, default=3.0)
    ap.add_argument("--dry", action="store_true")
    ap.add_argument(
        "--teach", action="store_true", help="also run the Teach-the-club messages that come after these events"
    )
    ap.add_argument("--no-edit", action="store_true", help="skip the date edit and rebuild (saves a run per event)")
    ap.add_argument("--ids", default="", help="comma list of event ids to run instead of --start/--count, e.g. L02,L06")
    ap.add_argument(
        "--teach-first",
        action="store_true",
        help="run every Teach message before the events (to check taught facts reach them)",
    )
    ap.add_argument("--name", default="results", help="results file name (without .jsonl) under output/live-round")
    args = ap.parse_args()
    global NO_EDIT  # noqa: PLW0603 (one flag for the whole round)
    NO_EDIT = args.no_edit
    for event in EVENTS:
        full_answer(event)  # every reply fits before any cost is spent (F-634)
    OUT.mkdir(parents=True, exist_ok=True)
    results = OUT / ("dry.jsonl" if args.dry else f"{args.name}.jsonl")
    done = {json.loads(x)["id"] for x in results.read_text().splitlines()} if results.exists() else set()
    client = make_client(args.dry)
    start_cost = cost(client)
    print(f"cost before: ${start_cost:.4f}")
    if args.teach_first:
        for t in TEACH:
            tr = teach(client, t)
            with results.open("a", encoding="utf-8") as fh:
                fh.write(json.dumps(tr, ensure_ascii=False) + "\n")
            print(t["id"], tr["flags"], tr.get("log"), f"${tr['cost']:.4f}")
    wanted = {x.strip() for x in args.ids.split(",") if x.strip()}
    batch = [e for e in EVENTS if e["id"] in wanted] if wanted else EVENTS[args.start : args.start + args.count]
    for ev in batch:
        if ev["id"] in done:
            continue
        if cost(client) >= Decimal(str(args.ceiling)):
            print("ceiling reached, stopping")
            break
        rec = one_event(client, ev)
        with results.open("a", encoding="utf-8") as fh:
            fh.write(json.dumps(rec, ensure_ascii=False) + "\n")
        print(ev["id"], rec.get("run_status"), rec.get("approve_status"), f"${rec.get('cost', 0):.4f}", rec["flags"])
        if args.teach:
            for t in [t for t in TEACH if t["after"] == ev["id"]]:
                tr = teach(client, t)
                with results.open("a", encoding="utf-8") as fh:
                    fh.write(json.dumps(tr, ensure_ascii=False) + "\n")
                print(t["id"], tr["flags"], f"${tr['cost']:.4f}")
    print(f"cost after: ${cost(client):.4f} (this batch ${cost(client) - start_cost:.4f})")


if __name__ == "__main__":
    main()
