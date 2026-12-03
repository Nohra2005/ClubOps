"""Synthetic proposal drafting through the frozen form contract."""

from __future__ import annotations

from datetime import datetime

from clubops.capabilities.validate import validate_answers
from clubops.contracts.club import CabinetSeat, ClubProfile, Person, RequesterDetails
from clubops.contracts.common import Origin, Role
from clubops.contracts.event import (
    Admission,
    AttendanceRange,
    Audience,
    Catering,
    EventSpec,
    EventType,
    Funding,
    Materials,
    Speaker,
    Venue,
    VenueKind,
)
from clubops.contracts.forms import DraftProposalRequest, FormTemplate
from clubops.contracts.rules import RuleApplication
from clubops.drafts.proposal import draft_proposal


def request(template: FormTemplate, *, materials: bool = False, catering: bool = False) -> DraftProposalRequest:
    start = datetime.fromisoformat("2026-12-03T14:00:00+02:00")
    spec = EventSpec(
        event_id="ev-synthetic-workshop",
        club_id="math-club",
        revision=2,
        title="Spreadsheet workshop",
        event_type=EventType.WORKSHOP,
        description="A synthetic spreadsheet workshop for students.",
        start=start,
        end=datetime.fromisoformat("2026-12-03T16:00:00+02:00"),
        venue=Venue(kind=VenueKind.CLASSROOM, name="Synthetic classroom"),
        audience=Audience.AUB_ONLY,
        expected_attendance=AttendanceRange(low=25, high=30),
        admission=Admission.FREE,
        funding=[Funding.NO_EXPENSES],
        needs_materials=materials,
        has_catering=catering,
        confirmed_by="m-president",
    )
    profile = ClubProfile(
        club_id="math-club",
        form_name="Synthetic Math Club",
        adviser=Person(first_name="Dr.", last_name="Example", aub_email="example@aub.edu.lb"),
        cabinet=[
            CabinetSeat(
                role=Role.PRESIDENT,
                member_id="m-president",
                person=Person(first_name="Alex", last_name="Sample", aub_email="alex@aub.edu.lb"),
                since=start.date(),
            )
        ],
        version=1,
    )
    return DraftProposalRequest(
        spec=spec,
        rules=RuleApplication(event_id=spec.event_id, spec_revision=2, rulebook=[], verdicts=[], requirements=[]),
        profile=profile,
        requester=RequesterDetails(member_id="m-president", aub_id="123456789", phone="12345678"),
        template=template,
    )


def test_fills_known_fields_and_leaves_unknowns_for_review(template: FormTemplate) -> None:
    draft = draft_proposal(request(template))
    assert draft.form_version == template.version
    assert draft.answers["q14"].value == "14:00"
    assert draft.answers["q16"].value == "16:00"
    assert draft.answers["q32"].value == "Example"
    assert draft.answers["q02"].value is None
    assert draft.answers["q27"].value == ["No expenses"]
    assert not validate_answers(template, draft)


def test_materials_on_official_form_remain_unknown_until_confirmed(template: FormTemplate) -> None:
    draft = draft_proposal(request(template, materials=True))
    assert draft.answers["q19"].value == "Yes"
    assert draft.answers["q34"].value is None
    assert all(draft.answers[f"q{i}"].value is None for i in range(34, 44))
    assert all(not draft.answers[f"q{i}"].sources for i in range(34, 44))
    assert {issue.code for issue in validate_answers(template, draft)} == {"form.required"}


def test_official_conditional_fields_are_present_without_invented_values(template: FormTemplate) -> None:
    draft = draft_proposal(request(template))
    assert len(draft.answers) + len(draft.attachments) == len(template.fields)
    assert all(draft.answers[f"q{i}"].value is None for i in range(34, 53))
    assert draft.answers["q13"].value == "2026-12-03"
    assert draft.answers["q15"].value == "2026-12-03"
    assert draft.answers["q14"].value == "14:00"
    assert draft.answers["q16"].value == "16:00"
    assert draft.answers["q01"].sources


def test_legacy_33_field_version_keeps_known_values_and_pending_answers(template: FormTemplate) -> None:
    legacy = FormTemplate.model_validate(
        {
            **template.model_dump(),
            "version": "2026-2027.0",
            "fields": [field.model_dump() for field in template.fields if int(field.field_id[1:]) <= 33],
        }
    )
    draft = draft_proposal(request(legacy))
    assert draft.form_version == legacy.version
    assert len(draft.answers) + len(draft.attachments) == 33
    assert "q34" not in draft.answers
    assert draft.answers["q14"].value == "14:00"
    assert draft.answers["q02"].value is None
    assert draft.answers["q02"].sources == []
    assert validate_answers(legacy, draft) == []


def test_catering_branch_of_52_field_form_stays_pending_without_facts(template: FormTemplate) -> None:
    assert len(template.fields) == 52
    draft = draft_proposal(request(template, catering=True))
    assert draft.answers["q20"].value == "Yes"
    unknown = [f"q{i}" for i in range(44, 53) if i not in (48, 52)]
    assert all(draft.answers[q].value is None and draft.answers[q].sources == [] for q in unknown)
    # never asked: "No" only as a default to check, with its reason, when no second caterer or partner was given (F-632)
    assert all(draft.answers[q].value == "No" and draft.answers[q].origin is Origin.DEFAULT for q in ("q48", "q52"))
    assert all(draft.answers[q].note for q in ("q48", "q52"))
    assert {issue.code for issue in validate_answers(template, draft)} == {"form.required"}


def test_each_person_pays_for_themselves_is_no_expenses_on_the_form() -> None:
    """D-181: the new funding value is not an OSA form choice; the club covers nothing, so the form says No expenses.
    A club source next to it is kept as it is."""
    from clubops.contracts.forms import FormField
    from clubops.drafts.proposal import _event_value

    field = FormField.model_validate(
        {
            "field_id": "q27",
            "label": "How do you plan to cover the expenses of your event?",
            "type": "multi_choice",
            "required": True,
            "choices": ["Club Account", "External Sponsor", "Faculty/Department Aid", "USFC", "No expenses"],
            "source": "event.funding",
        }
    )
    base = {"event_id": "ev-synthetic-walk", "club_id": "math-club", "revision": 1}
    alone = EventSpec(**base, funding=[Funding.PARTICIPANTS_PAY])
    mixed = EventSpec(**base, funding=[Funding.CLUB_ACCOUNT, Funding.PARTICIPANTS_PAY])
    assert _event_value(alone, field) == ["No expenses"]
    assert _event_value(mixed, field) == ["Club Account"]


def test_every_enum_answer_is_one_of_the_forms_exact_choices(template: FormTemplate) -> None:
    """F-620: Q22 said "aub and non aub students", not a form choice. Every value of every enum-backed choice field
    must come out as the form's exact choice text."""
    from clubops.drafts.proposal import _event_value

    base = {"event_id": "ev-synthetic-choices", "club_id": "math-club", "revision": 1}
    enums = {"event_type": EventType, "audience": Audience, "admission": Admission, "funding": Funding}
    fields = {f.source.removeprefix("event."): f for f in template.fields if f.source.removeprefix("event.") in enums}
    assert set(fields) == set(enums)
    for name, enum in enums.items():
        for member in enum:
            extra = {"event_type_other": "Synthetic other"} if member is EventType.OTHER else {}
            spec = EventSpec(**base, **{name: [member] if name == "funding" else member}, **extra)
            value = _event_value(spec, fields[name])
            assert value is not None, member
            assert set([value] if isinstance(value, str) else value) <= set(fields[name].choices), member
    assert _event_value(EventSpec(**base, audience=Audience.AUB_AND_GUESTS), fields["audience"]) == (
        "AUB students and Non-AUB students"
    )


def test_a_value_that_is_not_a_form_choice_is_left_for_a_person(template: FormTemplate) -> None:
    """F-620: if the form's wording changes, the draft asks a person instead of writing a non-choice."""
    from clubops.drafts.proposal import _event_value

    field = next(f for f in template.fields if f.source == "event.audience")
    renamed = field.model_copy(update={"choices": ["AUB students only", "Open to everyone"]})
    spec = EventSpec(event_id="ev-synthetic-open", club_id="math-club", revision=1, audience=Audience.AUB_AND_GUESTS)
    assert _event_value(spec, renamed) is None


def test_an_end_the_planner_assumed_is_a_default_not_stated(template: FormTemplate) -> None:
    """F-621: the planner's two-hour end was labelled "stated" on the proposal; a planner-set value is a default."""
    base = request(template)
    assert draft_proposal(base).answers["q16"].origin.value == "stated"
    guessed = base.spec.model_copy(update={"assumed": {"end": "assumed two hours after the start"}})
    answer = draft_proposal(base.model_copy(update={"spec": guessed})).answers["q16"]
    assert answer.value == "16:00" and answer.origin.value == "default"


def test_description_follows_the_current_facts_not_the_typed_words(template: FormTemplate) -> None:
    """F-622: Q18 was the first typed prompt; after a date edit it still named the old date."""
    base = request(template)
    moved = base.spec.model_copy(
        update={
            "description": "Workshop on 1 January 2027 at 9am.",  # stale words, never copied
            "start": datetime.fromisoformat("2026-12-11T07:00:00+02:00"),
            "end": datetime.fromisoformat("2026-12-11T09:00:00+02:00"),
            "has_catering": True,
            "catering_items": ["water"],
        }
    )
    answer = draft_proposal(base.model_copy(update={"spec": moved})).answers["q18"]
    assert answer.value == (
        "Spreadsheet workshop: a workshop on Friday 11 December 2026, 07:00 to 09:00, at Synthetic classroom. "
        "For AUB students only, about 25-30 people. Free entry. Food and drinks: water."
    )
    assert answer.origin is Origin.COMPUTED
    assumed = moved.model_copy(update={"assumed": {"end": "no end given"}})
    assert "09:00" not in str(draft_proposal(base.model_copy(update={"spec": assumed})).answers["q18"].value)


def test_speaker_details_are_an_answer_beside_the_cv_file(template: FormTemplate) -> None:
    """F-623 (live L02, L06, L08, T12, T13): Q21 asks for each speaker's name, nationality and subject and a CV.
    It was typed as a file only, so the names never reached the Proposal tab. Every part is kept; a missing one
    is named for a person to fill."""
    base = request(template)
    assert "q21" not in draft_proposal(base).answers  # no speaker, no row
    spec = base.spec.model_copy(
        update={
            "speakers": [
                Speaker(first_name="Sam", last_name="Synthetic", nationality="Lebanese", topic="Sports nutrition"),
                Speaker(first_name="", last_name="", nationality="", topic="Injury care"),
            ]
        }
    )
    draft = draft_proposal(base.model_copy(update={"spec": spec}))
    answer = draft.answers["q21"]
    assert answer.value == (
        "Sam Synthetic, Lebanese, Sports nutrition; name not given, nationality not given, Injury care"
    )
    assert answer.origin is Origin.STATED and answer.sources
    assert [a.field_id for a in draft.attachments if a.field_id == "q21"] == ["q21"]  # the CV is still needed
    assert not [i for i in validate_answers(template, draft) if i.path == "answers.q21"]


def test_a_speaker_with_a_part_not_given_is_not_an_answer_yet(template: FormTemplate) -> None:
    """F-648 (live batch 3 Dec, L08, T07): Q21 read "name not given, nationality not given, subject not given" as a
    stated answer, so an unfinished row looked done. The note now says it is not finished; Q18 names no empty "()"."""
    from clubops.drafts.proposal import CV_NOTE, SPEAKER_GAP_NOTE

    base = request(template)
    whole = Speaker(first_name="Sam", last_name="Synthetic", nationality="Lebanese", topic="Sports nutrition")
    blank = Speaker(first_name="", last_name=" ", nationality="", topic="")
    done = draft_proposal(base.model_copy(update={"spec": base.spec.model_copy(update={"speakers": [whole]})}))
    assert done.answers["q21"].note == CV_NOTE
    spec = base.spec.model_copy(update={"speakers": [whole, blank]})
    draft = draft_proposal(base.model_copy(update={"spec": spec}))
    assert draft.answers["q21"].note == SPEAKER_GAP_NOTE
    assert "name not given, nationality not given, subject not given" in str(draft.answers["q21"].value)
    assert "Speakers: Sam Synthetic (Sports nutrition); name not given." in str(draft.answers["q18"].value)


def test_the_description_says_what_happens_and_follows_a_date_edit(template: FormTemplate) -> None:
    """F-624: Q18 held only the facts in fields; what happens at the event was left for the cabinet to add by hand."""
    base = request(template)
    spec = base.spec.model_copy(update={"activities": "Members practise formulas in pairs and share tips"})
    moved = spec.model_copy(update={"start": datetime.fromisoformat("2026-12-11T07:00:00+02:00"), "end": None})
    answer = str(draft_proposal(base.model_copy(update={"spec": moved})).answers["q18"].value)
    assert answer.startswith(
        "Spreadsheet workshop: a workshop on Friday 11 December 2026, 07:00, at Synthetic classroom. "
        "Members practise formulas in pairs and share tips. "
    )


def test_catering_materials_and_sdgs_the_cabinet_gave_fill_their_fields(template: FormTemplate) -> None:
    """F-629 (live S01, S03, verification 2 Dec): the people count, the caterer and "one table" were known but Q34,
    Q44, Q45 and Q28's suppliers stayed empty, and Q12 (SDGs) was never filled. Each given part fills its field;
    a part not given stays for a person; SDGs are the form's exact choices, marked as ClubOps's guess."""
    base = request(template, materials=True, catering=True)
    spec = base.spec.model_copy(
        update={
            "catering_items": ["pizza", "water"],
            "catering": Catering(suppliers=["Synthetic Pizzeria"], people=40),
            "materials": Materials(tables=1),
            "sdgs": [3, 4],
        }
    )
    draft = draft_proposal(base.model_copy(update={"spec": spec}))
    values = {k: a.value for k, a in draft.answers.items()}
    assert values["q34"] == "1" and values["q35"] is None  # chairs were not given
    assert values["q45"] == "40" and values["q46"] is None and values["q47"] is None
    assert values["q44"] == "Synthetic Pizzeria - pizza, water"
    assert values["q28"] == "pizza, water (from Synthetic Pizzeria)"
    assert values["q12"] == ["SDG 3: Good Health and Well-Being", "SDG 4: Quality Education"]
    assert draft.answers["q12"].origin is Origin.INFERRED and draft.answers["q12"].note
    issues = [i for i in validate_answers(template, draft) if i.path in {f"answers.q{n}" for n in (12, 34, 44, 45)}]
    assert [i.code for i in issues] == ["form.inferred_needs_check"]  # Q12 only: a person checks the guess


def test_the_planner_may_pick_only_the_forms_own_sdg_choices(template: FormTemplate) -> None:
    """F-629: the SDG list the model chooses from is the form's Q12 choices, word for word."""
    from clubops.agent.planner import SDG_CHOICES

    q12 = next(f for f in template.fields if f.field_id == "q12")
    assert list(SDG_CHOICES) == q12.choices
