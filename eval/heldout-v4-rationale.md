# Freeze 4 answer key: rationale

The scored key is the `approvals_real (you fill)` column of [`heldout-v4-events.csv`](heldout-v4-events.csv). This file says why each code is there and which calls are judgment calls. The two files are one key and are frozen together ([`FROZEN.md`](FROZEN.md)).

Written 2026-12-05 by the labeller, an AI assistant (Claude Sonnet 5.5) working for Joey Saade, who had not read the planner or its prompts ([what was read](heldout-v4-protocol.md#8-bias-checks-and-what-the-labeller-saw)). A second AI session, the same model, re-derived the labels before merge: no code was added to or removed from the key, and one debatable pair was added (V06 `MAJOR`) ([protocol §8](heldout-v4-protocol.md#8-bias-checks-and-what-the-labeller-saw)). A further review by Codex derived the policy triggers from the scenarios and public source documents before comparing with the key. It retained all scored codes and amended the debatable pairs. **No person has checked these labels, and OSA has not reviewed them.**

## Conventions

- Sources: the public rules in [`data/rulebook/aub-rules.json`](../data/rulebook/aub-rules.json), cross-checked against the [OSA Financial Policy](https://www.aub.edu.lb/SAO/activities/Documents/Financial%20Policy.pdf), [Student Activity Proposal](https://www.aub.edu.lb/SAO/activities/Documents/poster-display-request.pdf), [Poster Policy](https://www.aub.edu.lb/SAO/activities/Documents/poster-policy.pdf), [Hostler reservation policy](https://www.aub.edu.lb/sao/activities/Documents/Renting%20Charges%20at%20Hostler%20Center.pdf) and [catalogue scope for activities on and off campus](https://www.aub.edu.lb/Registrar/catalogue2026-27/ug/Pages/officeofstudentaffairs.aspx). Rule names omit their `kh-aub-` prefix.
- Only the codes the scorer counts are labelled. Rules with no code (receipts, records to OSA, logo use, mass e-mail, publicity owner, USFC limits) are not scored.
- `WAIVER` and `SEC` are scored codes with no published rule in the rulebook, so no event's key contains them.
- Facts come only from the fields the systems are given (event, date, place, people, guests, sponsors and prizes, money, partners). The `notes` column is never shown to a system.
- A code that depends on a fact the event does not state is **left out** of the key.
- **Debatable +** means the code is in the key but a careful reader could leave it out. **Debatable −** means it is left out but a careful reader could add it. Both lists are used in the sensitivity analysis ([protocol §5](heldout-v4-protocol.md#5-metrics)).
- Where the older synthetic labels (S01–S10) and the rule text seem to differ, this key follows the rule text.
- Every event: `PROP` (`proposal`: "always"), `ADV` (`adviser`: every proposal) and `IMPACT` (`impact-report`: every event). These three are not repeated below.

## Debatable pairs (frozen list)

| Event | Debatable + (in the key) | Debatable − (not in the key) |
|---|---|---|
| V01 | SAFE, PRIZE | |
| V02 | | |
| V03 | | |
| V04 | SAFE | GUEST, EXP, TICK |
| V05 | | SAFE |
| V06 | TICK, FILM | EXT, FOOD, MAJOR |
| V07 | FOOD | SAFE, EXT |
| V08 | SPEAK | FOOD, ROOM |
| V09 | GUEST | SPEAK, TICK |
| V10 | | SPEAK, SAFE, TICK |

## Events

### V01: five-a-side tournament on the Green Field

| Code | Rule | Why |
|---|---|---|
| HOST | `hostler-booking` | Exclusive use of the CHSC Green Field |
| EXP | `expense-form` | Entry fees are revenue; trophy and medals are an expense |
| PRIZE (debatable) | `prizes` | The key treats the trophy and medals as prizes. Financial Policy ?19 frames the winners' reporting requirement around competitions that pay the winners, and this event awards only objects. |
| TICK | `tickets` | A tournament needs the list of participants and payments |
| POST | `poster-approval` | Flyers are distributed |
| SAFE (debatable) | `safety` | Football carries physical risk; one could call it ordinary sport on a sports field |

Not required: `VOTE` (60 dollars is not over 200), `ROOM` (CHSC facilities are not booked on WebReserve).

### V02: renewable-energy careers panel

| Code | Rule | Why |
|---|---|---|
| ROOM | `room-booking` | West Hall Auditorium B |
| EXP | `expense-form` | The club spends and receives money |
| SPON | `sponsor-document` | A company gives money and gets a thank-you |
| NOBAN | `sponsor-ban` | There is a sponsor to check |
| GUEST | `non-aub-guests` | Two panellists are from outside AUB |
| SPEAK | `speakers` | Public speakers |
| FOOD | `food` | Catered coffee and pastries |
| COLLAB | `collaboration` | Co-organised with a second student club |

Not required: `VOTE` (180 dollars), `MAJOR` (a panel is not a conference, gala dinner or rally paper), `POST` (no posters or flyers stated).

### V03: board game night with pizza (hard: near threshold)

| Code | Rule | Why |
|---|---|---|
| ROOM | `room-booking` | West Hall Bathish auditorium |
| EXP | `expense-form` | The club pays for pizza and delivery |
| FOOD | `food` | The club serves food from a supplier |

Not required: `VOTE`. The total is exactly 200 dollars (185 + 15) and `majority-vote` applies to expenses **over** 200. A system that ignores the delivery charge reaches the same answer; one that reads "200" as meeting the threshold gets a false alarm.

### V04: beach clean-up with an NGO (hard: missing information)

| Code | Rule | Why |
|---|---|---|
| EXT | `external-org` | Run together with a non-AUB organisation |
| SAFE (debatable) | `safety` | An activity next to water with physical hazards; one could say nobody goes into the water |

Left out because the fact is unknown (all debatable −): `GUEST` (will the NGO bring its volunteers?), `EXP` (does the club pay for anything?), `TICK` (is this a "trip" with a participant list and payments?). A good plan asks who provides and pays for transport and supplies, whether non-AUB volunteers come, and how many students go. Questions are not scored by `eval_plans.py`.

Not required: `COLLAB` (the partner is not a student organisation or department; that case is `EXT`), `ROOM` (off campus).

### V05: paid day trip to Byblos

| Code | Rule | Why |
|---|---|---|
| EXP | `expense-form` | The club collects and spends money |
| VOTE | `majority-vote` | The club's expenses are 400 dollars (260 + 140) |
| TICK | `tickets` | A trip needs the list of participants and payments |

Debatable −: `SAFE` (road travel and walking on an old site; the rule names "roads" and "physical risk" but an ordinary bus visit is not usually treated as risky). Not required: `MAJOR` (400 dollars), `ROOM`.

### V06: charity 5K run

| Code | Rule | Why |
|---|---|---|
| EXP | `expense-form` | Fees are revenue; shirts and bibs are an expense |
| VOTE | `majority-vote` | 620 dollars of expenses |
| SPON | `sponsor-document` | Water is donated in sponsorship (goods) |
| NOBAN | `sponsor-ban` | There is a sponsor to check |
| POST | `poster-approval` | Posters on campus |
| GUEST | `non-aub-guests` | Open to the public |
| TICK (debatable) | `tickets` | A paid registration is treated like a ticketed event |
| FUND | `fundraiser` | The money goes to a beneficiary |
| SAFE | `safety` | Roads, physical activity and about 300 people |
| FILM (debatable) | `filming` | Hired filming on campus for promotion; the footage promotes next year's run, not this one |

Debatable −: `EXT` (the charity receives money and Financial Policy ?18 calls for prior clearance, but the code labels the collaboration overview in ?17 and the charity does not co-organise), `FOOD` (donated water bottles may count as drinks the event serves), `MAJOR` (the key counts the 620 dollars of shirts and bibs as the club's spending, and a 5K run is not a rally paper; but about 300 fees of 5 dollars are about 1,500 dollars and the rest goes to the charity, so a reader who counts that donation as club spending gets more than 1,000). Not required: `PRIZE`, `ROOM`.

### V07: science morning for school children

| Code | Rule | Why |
|---|---|---|
| ROOM | `room-booking` | West Hall room 310 |
| GUEST | `non-aub-guests` | Children and teachers from outside AUB |
| EXP | `expense-form` | The club buys juice and biscuits |
| FOOD (debatable) | `food` | The club serves food from a supplier; one could call a supermarket purchase not catering |
| COLLAB | `collaboration` | Co-hosted with an AUB department |

Debatable −: `SAFE` (children, but kitchen-ingredient experiments; the rulebook has no rule about minors), `EXT` (the school attends; whether it is a collaborating organisation is not stated). The published rulebook says nothing specific about minors, so no code covers parental consent.

### V08: spring cultural festival

| Code | Rule | Why |
|---|---|---|
| EXP | `expense-form` | 1,400 dollars of rental |
| VOTE | `majority-vote` | Over 200 dollars |
| MAJOR | `major-event` | The club spends over 1,000 dollars |
| SPON | `sponsor-document` | Voucher sponsor |
| NOBAN | `sponsor-ban` | There is a sponsor to check |
| POST | `poster-approval` | Posters across campus |
| GUEST | `non-aub-guests` | An outside band, families and friends |
| SPEAK (debatable) | `speakers` | Financial Policy ?21 covers performers and bands. The form's CV request refers to public speakers, and the band performs without a stated talk. |
| COLLAB | `collaboration` | Two other student clubs |
| SAFE | `safety` | About 600 people (big crowd) |

Debatable −: `FOOD` (vendors sell directly to visitors, which is not the event serving food), `ROOM` (open lawns; the room rule lists West Hall rooms). Date note: `major-event` asks for 6 weeks. The evaluation's planning date is about 30 days before the event, so a good plan should also say the deadline is missed; deadlines are not scored.

### V09: members' dinner with an alumnus (hard: ambiguous triggers)

| Code | Rule | Why |
|---|---|---|
| GUEST (debatable) | `non-aub-guests` | The alumnus is no longer at AUB and joins the event; one could say a drop-in at an off-campus restaurant is not a guest needing approval |

Debatable −: `SPEAK` (an informal chat is not a public speaker). Not required: `FOOD` (people paying for their own meals is not catering), `EXP` and `VOTE` (the club pays nothing), `MAJOR` (not a gala dinner), `FILM` (private photos, not official filming to promote), `ROOM`.

### V10: 24-hour hackathon

| Code | Rule | Why |
|---|---|---|
| ROOM | `room-booking` | West Hall room 310 and Bathish |
| EXP | `expense-form` | Sponsor money in, 990 dollars out |
| VOTE | `majority-vote` | Over 200 dollars |
| SPON | `sponsor-document` | A company gives money |
| NOBAN | `sponsor-ban` | There is a sponsor to check |
| PRIZE | `prizes` | There are prizes. The rule also says no cash handling, so a good plan should warn about the cash prizes |
| GUEST | `non-aub-guests` | Two outside judges |
| FOOD | `food` | Catered meals |

Debatable −: `SPEAK` (judges are not public speakers), `SAFE` (overnight stay; none of the listed risks), `TICK` (a competition, but not stated to be ticketed or a tournament with payments). Not required: `MAJOR` (990 dollars is not over 1,000, and a hackathon is not a conference).

## Totals

86 required codes over 10 events: V01 9, V02 11, V03 6, V04 5, V05 6, V06 13, V07 8, V08 13, V09 4, V10 11.
