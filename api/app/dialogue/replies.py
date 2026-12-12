"""Reply templates in English and Roman Urdu.

These are the fallback writer and the draft the model rewrites. Voice: short and plain.
"What is your monthly electricity bill, roughly?", never "I'd be happy to help!".
"""

from __future__ import annotations

from app.dialogue.plan import HandoffReason, Note, ReplyKind, ReplyPlan
from app.domain.lead import Field, LeadFields, PropertyType, RoofOwnership, Timeline
from app.domain.money import format_pkr
from app.domain.phone import display_phone
from app.extraction.types import Language
from app.scoring.rules import Tier
from app.tools.estimate import Estimate

EN, UR = Language.EN, Language.ROMAN_UR

GREETING = (
    "Salaam. I'm the intake assistant for Roshni Solar, and you can write in English or "
    "Roman Urdu. What is your monthly electricity bill, roughly?"
)

QUESTIONS: dict[Language, dict[Field, str]] = {
    EN: {
        Field.MONTHLY_BILL: "What is your monthly electricity bill, roughly?",
        Field.ROOF: "Do you own the roof, or is the building rented?",
        Field.PROPERTY: "Is this for a house, a shop, an office or a factory?",
        Field.CITY: "Which city is the property in?",
        Field.TIMELINE: (
            "When would you like it installed: this month, in the next few months, or later?"
        ),
        Field.NAME: "What name should our salesperson ask for?",
        Field.PHONE: "What is the best number to call you on?",
    },
    UR: {
        Field.MONTHLY_BILL: "Aap ka mahana bijli ka bill taqreeban kitna aata hai?",
        Field.ROOF: "Chhat aap ki apni hai ya ghar kiraye par hai?",
        Field.PROPERTY: "Yeh ghar ke liye hai, dukaan, daftar ya factory ke liye?",
        Field.CITY: "Property kis sheher mein hai?",
        Field.TIMELINE: (
            "Installation kab chahiye: isi mahine, agle do teen mahine mein, ya baad mein?"
        ),
        Field.NAME: "Hamara salesperson kis naam se baat kare?",
        Field.PHONE: "Kis number par aap ko call karein?",
    },
}

EXAMPLES: dict[Language, dict[Field, str]] = {
    EN: {
        Field.MONTHLY_BILL: '"about 30,000"',
        Field.ROOF: '"own" or "rented"',
        Field.PROPERTY: '"house"',
        Field.CITY: '"Rawalpindi"',
        Field.TIMELINE: '"this month"',
        Field.NAME: '"Ayesha"',
        Field.PHONE: '"0300 1234567"',
    },
    UR: {
        Field.MONTHLY_BILL: '"30 hazar ke qareeb"',
        Field.ROOF: '"apni" ya "kiraye par"',
        Field.PROPERTY: '"ghar"',
        Field.CITY: '"Rawalpindi"',
        Field.TIMELINE: '"isi mahine"',
        Field.NAME: '"Ayesha"',
        Field.PHONE: '"0300 1234567"',
    },
}

ACKS: dict[Language, tuple[str, ...]] = {
    EN: ("Got it.", "Noted.", "Thanks."),
    UR: ("Theek hai.", "Samajh gaya.", "Shukriya."),
}

ROOF_TEXT: dict[Language, dict[RoofOwnership, str]] = {
    EN: {
        RoofOwnership.OWN: "own roof",
        RoofOwnership.RENTED: "rented building",
        RoofOwnership.SHARED: "shared roof",
    },
    UR: {
        RoofOwnership.OWN: "apni chhat",
        RoofOwnership.RENTED: "kiraye ka ghar",
        RoofOwnership.SHARED: "shared chhat",
    },
}
PROPERTY_TEXT: dict[Language, dict[PropertyType, str]] = {
    EN: {
        PropertyType.HOUSE: "A house",
        PropertyType.SHOP: "A shop",
        PropertyType.OFFICE: "An office",
        PropertyType.FACTORY: "A factory",
        PropertyType.OTHER: "A property",
    },
    UR: {
        PropertyType.HOUSE: "ghar",
        PropertyType.SHOP: "dukaan",
        PropertyType.OFFICE: "daftar",
        PropertyType.FACTORY: "factory",
        PropertyType.OTHER: "property",
    },
}
TIMELINE_TEXT: dict[Language, dict[Timeline, str]] = {
    EN: {
        Timeline.WITHIN_1_MONTH: "within a month",
        Timeline.MONTHS_1_3: "in 1 to 3 months",
        Timeline.MONTHS_3_6: "in 3 to 6 months",
        Timeline.LATER: "later",
    },
    UR: {
        Timeline.WITHIN_1_MONTH: "isi mahine",
        Timeline.MONTHS_1_3: "agle 1 se 3 mahine mein",
        Timeline.MONTHS_3_6: "3 se 6 mahine mein",
        Timeline.LATER: "baad mein",
    },
}

DEFER_QUESTION = {
    EN: "Our salesperson will answer that on the call.",
    UR: "Is ka jawab salesperson call par dega.",
}


def _first_name(fields: LeadFields) -> str:
    return fields.name.split()[0] if fields.name else ""


def _thanks(language: Language, fields: LeadFields) -> str:
    name = _first_name(fields)
    if language is UR:
        return f"Shukriya, {name}." if name else "Shukriya."
    return f"Thanks, {name}." if name else "Thanks."


def _lakh(amount: int) -> str:
    return f"{amount / 100_000:.1f}".rstrip("0").rstrip(".") + " lakh rupay"


def _article(number: int) -> str:
    """'An' before numbers said with a vowel sound: 8, 11, 18, 80 to 89, 800 to 899."""
    spoken = str(number)
    return "An" if spoken.startswith("8") or spoken in ("11", "18") else "A"


def estimate_sentence(language: Language, estimate: Estimate) -> str:
    years = f"{estimate.payback_years:g}"
    if language is UR:
        return (
            f"{estimate.system_kw} kW ka system is bill ka zyada hissa cover kar lega. Andazan "
            f"kharcha {_lakh(estimate.cost_pkr)}, aur taqreeban {years} saal mein paisa wapas."
        )
    return (
        f"{_article(estimate.system_kw)} {estimate.system_kw} kW system should cover most of "
        f"that bill. Rough cost "
        f"{format_pkr(estimate.cost_pkr)}, paying for itself in about {years} years."
    )


def _ack(plan: ReplyPlan) -> str:
    if not plan.acknowledged:
        return ""
    if Field.MONTHLY_BILL in plan.acknowledged and plan.fields.monthly_bill_pkr is not None:
        bill = plan.fields.monthly_bill_pkr
        return (
            f"{bill:,} rupay mahana, theek hai."
            if plan.language is UR
            else (f"{format_pkr(bill)} a month, got it.")
        )
    options = ACKS[plan.language]
    return options[plan.turn_index % len(options)]


def _notes(plan: ReplyPlan) -> list[str]:
    city = plan.fields.city or ""
    lines: list[str] = []
    for note in plan.notes:
        if note is Note.OUT_OF_AREA:
            lines.append(
                "Hum Islamabad aur Rawalpindi ke ilaqe mein install karte hain, "
                f"{city} is se bahar "
                "hai, phir bhi details aage bhej deta hoon."
                if plan.language is UR
                else f"We install around Islamabad and Rawalpindi, so {city} is outside our area, "
                "but I'll still pass your details on."
            )
        elif note is Note.RENTED_ROOF:
            lines.append(
                "Ghar kiraye ka hai, to malik ki ijazat zaroori hogi."
                if plan.language is UR
                else "Since the building is rented, the owner will need to agree."
            )
    return lines


def summary(language: Language, fields: LeadFields) -> str:
    parts_who = ", ".join(
        part
        for part in (fields.name, display_phone(fields.phone) if fields.phone else None)
        if part
    )
    bill = fields.monthly_bill_pkr
    roof = ROOF_TEXT[language][fields.roof_ownership] if fields.roof_ownership else ""
    timeline = TIMELINE_TEXT[language][fields.timeline] if fields.timeline else ""
    if language is UR:
        place = PROPERTY_TEXT[UR][fields.property_type] if fields.property_type else "property"
        where = f"{fields.city} mein {place}" if fields.city else place
        bill_text = f"bill {bill:,} rupay mahana" if bill is not None else ""
        rest = ", ".join(
            p for p in (where, roof, bill_text, f"installation {timeline}" if timeline else "") if p
        )
        return f"{parts_who}. {rest[:1].upper()}{rest[1:]}."
    place = PROPERTY_TEXT[EN][fields.property_type] if fields.property_type else "A property"
    where = f"{place} in {fields.city}" if fields.city else place
    bill_text = f"bill {format_pkr(bill)} a month" if bill is not None else ""
    rest = ", ".join(
        p for p in (where, roof, bill_text, f"installing {timeline}" if timeline else "") if p
    )
    return f"{parts_who}. {rest}."


def _join(*parts: str) -> str:
    return " ".join(part for part in parts if part)


def render(plan: ReplyPlan) -> str:
    """The template reply for a plan. Deterministic."""
    lang = plan.language
    fields = plan.fields
    phone = display_phone(fields.phone) if fields.phone else None
    defer = DEFER_QUESTION[lang] if plan.question else ""
    ask = QUESTIONS[lang][plan.ask] if plan.ask else ""

    match plan.kind:
        case ReplyKind.ASK:
            return _join(_ack(plan), *_notes(plan), defer, ask)
        case ReplyKind.CLARIFY:
            if plan.reason is not None and plan.ask is Field.PHONE:
                return (
                    'Number samajh nahi aaya. Kis number par call karein? Maslan: "0300 1234567".'
                    if lang is UR
                    else "I didn't catch a number. What number should they call? "
                    'For example: "0300 1234567".'
                )
            example = EXAMPLES[lang][plan.ask] if plan.ask else ""
            if lang is UR:
                return _join("Maaf kijiye, samajh nahi aaya.", ask, f"Maslan: {example}.")
            return _join("Sorry, I didn't catch that.", ask, f"For example: {example}.")
        case ReplyKind.ESTIMATE:
            estimate = estimate_sentence(lang, plan.estimate) if plan.estimate else ""
            return _join(
                _ack(plan) if Field.MONTHLY_BILL not in plan.acknowledged else "",
                *_notes(plan),
                estimate,
                defer,
                ask,
            )
        case ReplyKind.CONFIRM:
            estimate = estimate_sentence(lang, plan.estimate) if plan.estimate else ""
            check = (
                f"Yeh details dekh lein: {summary(lang, fields)} Kya yeh sahi hai?"
                if lang is UR
                else f"Here is what I have: {summary(lang, fields)} Is that right?"
            )
            return _join(*_notes(plan), estimate, defer, check)
        case ReplyKind.CONFIRM_AGAIN:
            again = (
                "Agar sab theek hai to haan likhein, warna bataein kya badalna hai."
                if lang is UR
                else "Please reply yes if that's right, or tell me what to change."
            )
            return _join(defer, again)
        case ReplyKind.ASK_CHANGE:
            return "Kya tabdeel karna hai?" if lang is UR else "What should I change?"
        case ReplyKind.DONE:
            return _done(plan, phone)
        case ReplyKind.HANDOFF:
            return _handoff(plan, phone)
        case ReplyKind.HANDOFF_ASK_PHONE:
            if plan.reason is HandoffReason.NOT_UNDERSTOOD:
                return (
                    "Mujhe theek se samajh nahi aa raha, is liye aap ko hamare salesperson se "
                    "milwata hoon. Kis number par call karein?"
                    if lang is UR
                    else "I'm not getting this right, so I'll pass you to a person. "
                    "What number should they call?"
                )
            return (
                "Zaroor, main kisi insaan se baat karwata hoon. Kis number par call karein?"
                if lang is UR
                else "Sure, I'll get a person. What number should they call?"
            )
        case ReplyKind.CLOSED:
            if lang is UR:
                base = (
                    f"Aap ki details hamari team ke paas hain, woh {phone} par call karenge."
                    if phone
                    else "Aap ki details hamari team ke paas hain."
                )
            else:
                base = (
                    f"Your details are with our team, and they'll call you on {phone}."
                    if phone
                    else "Your details are with our team."
                )
            return _join(defer, base)
        case ReplyKind.UPDATED:
            return (
                "Theek hai, record update kar diya."
                if lang is UR
                else "Got it, I've updated your record."
            )


def _done(plan: ReplyPlan, phone: str | None) -> str:
    lang, fields = plan.language, plan.fields
    thanks = _thanks(lang, fields)
    out_of_area = Note.OUT_OF_AREA in plan.notes or (
        plan.tier is Tier.COLD and fields.city and _is_outside(fields.city)
    )
    if out_of_area:
        return (
            f"{thanks} Hum abhi {fields.city} mein install nahi karte, lekin aap ki details "
            "mehfooz kar li hain."
            if lang is UR
            else f"{thanks} We don't install in {fields.city} yet, so I've saved your details in "
            "case that changes."
        )
    return (
        f"{thanks} Hamara salesperson do working days mein {phone} par call karega."
        if lang is UR
        else f"{thanks} A salesperson will call you on {phone} within two working days."
    )


def _is_outside(city: str) -> bool:
    from app.tools.service_area import lookup_service_area

    return lookup_service_area(city).in_area is False


def _handoff(plan: ReplyPlan, phone: str | None) -> str:
    lang, fields = plan.language, plan.fields
    if phone is None:
        return (
            "Main ne yeh baat cheet hamari team ko bhej di hai."
            if lang is UR
            else "I've passed this conversation to our team."
        )
    if plan.reason is HandoffReason.HOT_LEAD:
        thanks = _thanks(lang, fields)
        return (
            f"{thanks} Aap ki details sales team ko bhej di hain, aaj hi {phone} par call aayegi."
            if lang is UR
            else f"{thanks} Your details are with our sales team, and someone will call you on "
            f"{phone} today."
        )
    if plan.reason is HandoffReason.NOT_UNDERSTOOD:
        return (
            f"Mujhe theek se samajh nahi aa raha, is liye salesperson {phone} par call karega."
            if lang is UR
            else f"I'm not getting this right, so I've asked a salesperson to call you on {phone}."
        )
    return (
        f"Zaroor. Salesperson {phone} par aap ko call karega."
        if lang is UR
        else f"Sure. I've asked a salesperson to call you on {phone}."
    )
