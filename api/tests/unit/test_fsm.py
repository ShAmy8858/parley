from app.dialogue.fsm import DialogueState, RequestCallback, SyncLead, Turn, step
from app.dialogue.plan import HandoffReason, Note, Phase, ReplyKind
from app.domain.lead import Field, LeadFields, PropertyType, RoofOwnership, Timeline
from app.extraction.types import Intent, Language
from app.scoring.rules import Tier


def info(**values: object) -> Turn:
    return Turn(
        values={Field(key): value for key, value in values.items()}, intent=Intent.PROVIDE_INFO
    )


def say(intent: Intent, question: str | None = None) -> Turn:
    return Turn(values={}, intent=intent, question=question)


COMPLETE = LeadFields(
    monthly_bill_pkr=45_000,
    roof_ownership=RoofOwnership.OWN,
    property_type=PropertyType.HOUSE,
    city="Islamabad",
    timeline=Timeline.WITHIN_1_MONTH,
    name="Ayesha Khan",
    phone="+923001234567",
)


def test_demo_conversation_end_to_end() -> None:
    state = DialogueState()

    d = step(state, info(monthly_bill_pkr=45_000))
    assert (d.state.phase, d.reply.kind, d.reply.ask) == (Phase.COLLECT, ReplyKind.ASK, Field.ROOF)

    d = step(d.state, info(roof_ownership=RoofOwnership.OWN))
    assert d.reply.ask is Field.PROPERTY

    d = step(d.state, info(property_type=PropertyType.HOUSE))
    assert d.reply.ask is Field.CITY
    assert d.estimate is None

    d = step(d.state, info(city="Islamabad"))
    assert d.state.phase is Phase.ESTIMATE
    assert d.reply.kind is ReplyKind.ESTIMATE
    assert d.reply.ask is Field.TIMELINE
    assert d.estimate is not None and d.estimate.system_kw == 7

    d = step(d.state, info(timeline=Timeline.WITHIN_1_MONTH))
    assert (d.state.phase, d.reply.ask) == (Phase.COLLECT, Field.NAME)
    assert d.estimate is not None, "the estimate stays on the record once shown"

    d = step(d.state, info(name="Ayesha Khan"))
    assert d.reply.ask is Field.PHONE

    d = step(d.state, info(phone="+923001234567"))
    assert (d.state.phase, d.reply.kind) == (Phase.CONFIRM, ReplyKind.CONFIRM)
    assert d.actions == ()

    d = step(d.state, say(Intent.AFFIRM))
    assert d.state.phase is Phase.HANDOFF
    assert d.state.handoff_reason is HandoffReason.HOT_LEAD
    assert d.score is not None and d.score.score == 100 and d.score.tier is Tier.HOT
    assert d.actions == (SyncLead(), RequestCallback(HandoffReason.HOT_LEAD))


def test_warm_lead_is_done_without_a_handoff() -> None:
    fields = COMPLETE
    warm = DialogueState(
        phase=Phase.CONFIRM,
        fields=LeadFields(
            monthly_bill_pkr=20_000,
            roof_ownership=RoofOwnership.RENTED,
            property_type=PropertyType.HOUSE,
            city="Rawalpindi",
            timeline=Timeline.MONTHS_3_6,
            name=fields.name,
            phone=fields.phone,
        ),
        awaiting=None,
        estimate_shown=True,
    )
    d = step(warm, say(Intent.AFFIRM))
    assert d.state.phase is Phase.DONE
    assert d.score is not None and d.score.tier is Tier.WARM
    assert d.actions == (SyncLead(),)


def test_everything_in_one_message_goes_straight_to_confirm_with_the_estimate() -> None:
    d = step(
        DialogueState(),
        Turn(values={f: COMPLETE.get(f) for f in Field}, intent=Intent.PROVIDE_INFO),
    )
    assert d.state.phase is Phase.CONFIRM
    assert d.reply.kind is ReplyKind.CONFIRM
    assert d.reply.estimate is not None


def test_greeting_first_is_not_a_misunderstanding() -> None:
    d = step(DialogueState(), say(Intent.GREETING))
    assert d.reply.kind is ReplyKind.ASK and d.reply.ask is Field.MONTHLY_BILL
    assert d.state.misunderstood == 0


def test_two_failed_understandings_hand_off() -> None:
    state = DialogueState(
        phase=Phase.COLLECT, awaiting=Field.ROOF, fields=LeadFields(monthly_bill_pkr=30_000)
    )
    d = step(state, say(Intent.OTHER))
    assert d.reply.kind is ReplyKind.CLARIFY and d.reply.ask is Field.ROOF
    assert d.state.misunderstood == 1

    d = step(d.state, say(Intent.OTHER))
    assert d.state.phase is Phase.HANDOFF
    assert d.state.handoff_reason is HandoffReason.NOT_UNDERSTOOD
    assert d.reply.kind is ReplyKind.HANDOFF_ASK_PHONE
    assert d.actions == ()

    d = step(d.state, info(phone="+923001234567"))
    assert d.state.handoff_sent
    assert d.actions == (SyncLead(), RequestCallback(HandoffReason.NOT_UNDERSTOOD))


def test_understanding_resets_the_counter() -> None:
    state = DialogueState(phase=Phase.COLLECT, awaiting=Field.ROOF, misunderstood=1)
    d = step(state, info(roof_ownership=RoofOwnership.OWN))
    assert d.state.misunderstood == 0


def test_request_for_a_person_with_a_phone_hands_off_at_once() -> None:
    state = DialogueState(
        phase=Phase.COLLECT, awaiting=Field.NAME, fields=LeadFields(phone="+923001234567")
    )
    d = step(state, say(Intent.REQUEST_HUMAN))
    assert d.reply.kind is ReplyKind.HANDOFF
    assert d.actions == (SyncLead(), RequestCallback(HandoffReason.REQUESTED))


def test_handoff_without_a_number_gives_up_after_two_tries() -> None:
    d = step(DialogueState(phase=Phase.COLLECT, awaiting=Field.ROOF), say(Intent.REQUEST_HUMAN))
    assert d.reply.kind is ReplyKind.HANDOFF_ASK_PHONE
    d = step(d.state, say(Intent.OTHER))
    assert d.reply.kind is ReplyKind.CLARIFY and d.reply.ask is Field.PHONE
    d = step(d.state, say(Intent.OTHER))
    assert d.state.handoff_sent
    assert d.actions == (RequestCallback(HandoffReason.REQUESTED),), "no CRM write without a phone"


def test_confirm_deny_then_correction_then_affirm() -> None:
    state = DialogueState(phase=Phase.CONFIRM, fields=COMPLETE, awaiting=None, estimate_shown=True)
    d = step(state, say(Intent.DENY))
    assert d.reply.kind is ReplyKind.ASK_CHANGE and d.state.phase is Phase.CONFIRM
    d = step(d.state, info(phone="+923217654321"))
    assert d.reply.kind is ReplyKind.CONFIRM
    assert d.state.fields.phone == "+923217654321"
    d = step(d.state, say(Intent.AFFIRM))
    assert SyncLead() in d.actions


def test_unclear_answers_at_confirm_hand_off_after_two() -> None:
    state = DialogueState(phase=Phase.CONFIRM, fields=COMPLETE, awaiting=None, estimate_shown=True)
    d = step(state, say(Intent.OTHER))
    assert d.reply.kind is ReplyKind.CONFIRM_AGAIN
    d = step(d.state, say(Intent.OTHER))
    assert d.state.handoff_reason is HandoffReason.NOT_UNDERSTOOD
    assert d.state.handoff_sent


def test_new_details_after_done_resync_the_crm() -> None:
    done = DialogueState(phase=Phase.DONE, fields=COMPLETE, awaiting=None, estimate_shown=True)
    d = step(done, info(name="Ayesha K. Malik"))
    assert d.reply.kind is ReplyKind.UPDATED
    assert d.actions == (SyncLead(),)
    d = step(d.state, say(Intent.OTHER))
    assert d.reply.kind is ReplyKind.CLOSED and d.actions == ()


def test_out_of_area_and_rented_notes() -> None:
    state = DialogueState(phase=Phase.COLLECT, awaiting=Field.CITY)
    d = step(state, info(city="Lahore", roof_ownership=RoofOwnership.RENTED))
    assert Note.OUT_OF_AREA in d.reply.notes
    assert Note.RENTED_ROOF in d.reply.notes
    assert d.service_area is not None and d.service_area.in_area is False


def test_question_is_answered_and_the_same_field_asked_again() -> None:
    state = DialogueState(
        phase=Phase.COLLECT, awaiting=Field.ROOF, fields=LeadFields(monthly_bill_pkr=30_000)
    )
    d = step(state, say(Intent.ASK_QUESTION, question="Do you handle net metering?"))
    assert d.reply.kind is ReplyKind.ASK and d.reply.ask is Field.ROOF
    assert d.reply.question == "Do you handle net metering?"
    assert d.state.misunderstood == 0


def test_language_follows_the_visitor() -> None:
    turn = Turn(
        values={Field.MONTHLY_BILL: 45_000}, intent=Intent.PROVIDE_INFO, language=Language.ROMAN_UR
    )
    assert step(DialogueState(), turn).reply.language is Language.ROMAN_UR
    no_language = Turn(values={}, intent=Intent.GREETING)
    state = DialogueState(language=Language.ROMAN_UR)
    assert step(state, no_language).state.language is Language.ROMAN_UR
