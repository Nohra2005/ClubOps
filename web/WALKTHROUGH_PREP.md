# Submission video preparation

Task C-53 / C-30 submission follow-up. The professor-facing [walkthrough](PROFESSOR_WALKTHROUGH.md) is the one entry point. This file is the team checklist and word-for-word narration for its **three** checkpoint videos: beginning, middle and end. These videos guide the live review; they are not backups or substitutes for it.

## Team checklist

- [x] Beginning video supplied by Christophe and linked in README/walkthrough: https://youtu.be/mE82OYmt1oA. Playback/visibility has not been independently verified.
- [x] Middle video supplied and linked: https://youtu.be/3cnNpuV11HU. Playback/visibility has not been independently verified.
- [x] Closing video supplied and linked: https://youtu.be/z_6Wg6FtEg0.
- [ ] Verify playback and visibility of all three videos while logged out.
- [ ] Confirm the private contact method Dr. Mohanna will use if access fails; the guide asks him to contact the team without publishing personal contact details.
- [x] Christophe confirmed Dr. Mohanna's Gmail is already in Google test users and has the President/Admin sign-in choice. Frontend chooser and landing behavior inspected; do not describe this as an independent live login as Dr. Mohanna.
- [x] Provider-key controls were checked in the existing live session; the dated gallery shows the input and Save and check key control. No new key was saved during capture.
- [x] Checked **100 km run** in production on 5 December: Planned, 26 tasks, source links, Reminders, Plan notes and populated Proposal. It is not approved; message drafts say Not written yet. The guide preserves that original and performs edits/generation on the reviewer's new event. No saved step-history control was visible on the demo event.
- [x] Report PDF exists at `web/report/submission/report.pdf`; rebuilt and visually inspected with the supplied operations snapshot. Final evaluation integration is still pending.
- [ ] Record at 1080p with browser zoom and cursor readable. Avoid exposing account menus, private email or secrets. Add captions and verify the exported videos before inserting links.
- [x] Verified 13 consecutive blocks totaling 120 minutes, including 18 minutes of free exploration and the closing video.
- [ ] After the session, clean up test events and any inaccurate facts they proposed.

The team's 10-minute course presentation is **completed**; it is not part of this submission walkthrough. The word-for-word narration and shot directions for the three submission videos are in [checkpoint-video-scripts.md](demo/checkpoint-video-scripts.md).

## Handover review boundary

Dr. Mohanna keeps President access throughout. The walkthrough covers role references and his own interview preparation/answers, with explicit stops before invitations, acceptance, leaving or cabinet replacement. Do not prepare a successor invitation for his account. The real succession/access change is not part of his live route.

## Additional screenshots worth collecting

The current live gallery covers source provenance, Review, proposals, tasks and key setup. Two additional images would add value: the President/Admin sign-in chooser and the Admin overview. Capture them from a legitimately authenticated dual-role session and label the account/mode appropriately. Do not imitate Dr. Mohanna, forge the chooser response, or publish personal/admin records. The chooser itself is implemented in `web/src/components/RoleChoice.tsx`, invoked by the Google sign-in callback through `signInAndLand`. A screenshot of those screens has not yet been captured in the production evidence set.

## Publication layout

Put the beginning video first in the root README, followed by a direct link labelled `web/PROFESSOR_WALKTHROUGH.md`. The README describes the project and links supporting materials; it does not duplicate sign-in or walkthrough steps. The separate guide contains every timed action, expected observation and agent challenge. The beginning link is now published in both README and guide. The first script explicitly names that file.

## Final evidence integration from the grading slides

- [x] Added early user/problem, representative result, baseline and difficult-case orientation, plus linked HOW_IT_WORKS.md and a short agentic explanation in video one.
- [x] Privacy wording follows Christophe's confirmation of the review behavior: AUB ID and telephone are filled with default demonstration values. Earlier repository inspection described a manual-field path; that is not an independent check of the confirmed live behavior.
- [ ] Integrate Tatiana's final evaluation with fresh-case denominators, final state, model/tool traces, latency/retries and cost per successful task. Do not substitute interface screenshots or scripted timings for these measurements.
- [ ] Keep Joey's raw-65-point optimization/rubric mapping with his work; check its final links after integration.
- [ ] Ensure final report, Q&A and README agree about measured results and remaining limits.

## Ready-to-finalize inputs

- All three video URLs are now linked. Final evaluation and rubric integration remain below.
- Tatiana's final evaluation PR or results paths plus a clear ready-to-integrate signal.
- Joey's completed rubric/optimization PR or paths so the final evidence links can be reconciled.
- Confirm the private contact method Dr. Mohanna already has for access issues; no personal number needs publishing.

The current app gallery and the readable operations snapshot provide sufficient interface/monitoring coverage for this package. Further screenshots are optional, especially the role chooser/Admin overview; they do not replace evaluation traces or measured outcomes.

Latest preflight: synced main at `4f779df0`, resolved README entry conflict while preserving the welcome video, checked local review links/timing, rebuilt the 18-page report and reran the offline public evaluation successfully. Freeze 4 is now identified as current; no final comparison is invented. The old middle URL is superseded by https://youtu.be/3cnNpuV11HU.
