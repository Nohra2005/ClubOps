# Handoff log — Event packet (intake, rules, proposal, approval queue UI)

Owner: Joey Saade. Covers `intake`, `apply-rules`, `draft-proposal` (the agentic halves of the event packet pipeline — `plan-backward` and the approval gate itself are deterministic and already built), and whatever UI surfaces the approval queue.

See `docs/handoff/TEMPLATE.md` for the entry format. Append new entries at the bottom.

No entries yet — `intake`, `apply-rules` and `draft-proposal`'s contracts exist and are contract-tested (see `src/clubops/contracts/event.py`, `rules.py`, `forms.py`), but none of the three capabilities are implemented yet. Start your first entry here once you begin.

## 2026-12-01 — Tatiana's session (claude/project-thread-66s022, T-52)

**Did:** rules are now read by the model (rules-judge-v3), every rule except "always" and club-only ones, one call per check, each answer quoting the event; code checks only the shape and that quotes are really in the event (D-183). Rules got an "applies when" line from their own sources (D-182). Open rules carry a question and who to ask, show as that question, and add no task (D-184). The planner records facts before checking rules (D-185). New `Funding.participants_pay` (D-181, SCHEMA_VERSION 0.4.0).

**State:** `make check` and `web npm run check` pass locally; PR open. No live run yet (needs the OK and the VM key).

**Next:** live check of 3 events (self-paid outing, sponsored event, a dinner the club pays) within the 20-event allowance; then the separate PR for the wrong rules (poster approval, Hostler vs WebReserve, route venue, room contact as a tip).

**Open questions / blockers:** the web change (question text instead of "Check this") is in Christophe's folder and needs his review.

## 2026-12-01 - T-53 planning answer history

**Did:** Kept interview and approval answers outside the editable event description, including answers already stored there. Rebuilds retain the edited date and confirmed details, and an older run cannot overwrite a newer revision. Unclear facts remain open for clarification.

**Next:** Verify a date change followed by answers on the deployed UI after release.

## 2026-12-01 - T-63 cabinet-wide calendar delivery

**Did:** Added an explicit audience flag for approved procedure steps and their plan tasks. Approval sends those calendar items to the entire cabinet, including multiple holders of the same role. The plan keeps a task lead.

**Validation:** Extended the synthetic teaching and Calendar regressions.

## 2026-12-02 - Team grading follow-up (T-64)

**Did:** Added the T-64 work package, effort estimate, verification steps and evidence requirements to [TASKS.md](../../TASKS.md#t-64-measure-planner-acceptance-and-publish-the-application-report).

**State:** Assigned for implementation. Acceptance checks and final evidence are pending.

**Next:** Start with the predeclared planner thresholds and archive one paired decision trace.

**Open questions / blockers:** Begin with synthetic data. Record any unavailable officer, private labels or provider access in the final report. Each owner should bring one measured result, one technical decision and one observation that would change their recommendation to the joint rehearsal.

## 2026-12-03 - UI test batch, first two events (W01 outside race, L08 alumni panel)

**Did:** Fixed three planner faults seen by hand in the UI: a step cut off at 1200 tokens (F-653), a leftover "other" type wording that failed updates (F-654), and "not needed" overwriting recorded free entry (F-655). D-349, D-350.

**State:** The test sheet and stop benchmark are in the project files (`testing/ui-test-sheet-2026-12-03.md`). Two data fixes on the host are for Tatiana in Knowledge: the room-booking contact stored as a rule, and the 24 November proposal deadline.

**Next:** The remaining 8 UI events, then fixes for whatever breaks the benchmark. Hard stop 6 PM Beirut.

**Open questions / blockers:** Switching browser tabs during a run loses the page's progress (web, Christophe).

## 2026-12-03 - UI test batch, second set (T07, L01, A05, A04, O05, S01, C05)

**Did:** Fixed three more faults from the hand tests: a ticket price before entry is known failed the update (F-656), a rebuild changed the first plan's habit steps and was approved unseen (F-657), and a club budget of zero was never recorded so receipts and the members' vote stayed open (F-658). D-351 to D-353. Planner prompt v31.

**State:** Open and not fixed: rule questions for a place that is already known (Hostler, WebReserve, SAU asked for a club room, a lounge, a cafe: seen on 4 of 9 events). Web items passed to Christophe and Joey via the coordinator (questions shown twice, "took too long" while the server finishes, grey Approve without a clear next step, no Restore, event title on calendar items).

**Next:** Deploy, then re-run only the events that failed (W01, L08, O05, C05).

## 2026-12-03 ? C-63 cross-owner UX audit fixes

**Did:** user authorized Christophe's thread to fix audit items across ownership. Module-level after-event body model accepts JSON. Task edits persist and queue calendar state, including impact-form alias; regenerated items preserve completion. Completing tasks before approval is refused. Handover notes persist without Google and complete when answers arrive; their links select the assigned officer.

**State:** isolated `fix/c63-ux-audit`; local checks in progress, synthetic only, no deployment or live provider writes.

**Next:** review PR and green CI. Existing calendar sync tests cover done-state reminder removal. Web audit disposition is in `docs/handoff/web.md`; D/F allocation pending #298/#321.
