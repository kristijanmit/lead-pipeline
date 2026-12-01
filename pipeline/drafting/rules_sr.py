"""Serbian drafting rule set (`language: sr`) — the operator's ONIX outreach rules
(docs/OUTREACH.md), moved here unchanged from drafter.py in v2 step 7.

Viber/Whatsapp has its own format (found on Google Maps, offers a free example,
may cite reviews); it applies only where the market's mobile channel is labelled
"Viber/Whatsapp" (Serbia).
"""

from __future__ import annotations

from pipeline.drafting.rules import Rules
from pipeline.schema import Lead

SYSTEM = (
    "You write short first-contact outreach messages in Serbian for a small web studio. "
    "Output only the requested fields."
)

NO_DETAIL_NOTE = "no concrete detail found"  # verify_note marker; drafter.NO_DETAIL_NOTE is the same text

# (label, regex): substrings as before step 7 ("zvezdic", "recenzij" are stems)
BANNED = (
    ("bez obaveze", r"bez obaveze"), ("besplatno", r"besplatno"), ("ove nedelje", r"ove nedelje"),
    ("lighthouse", r"lighthouse"), ("seo", r"seo "), ("nisam uspeo", r"nisam uspeo"),
    ("nisam pronašao", r"nisam pronašao"), ("nemate sajt", r"nemate sajt"),
    ("unapređujem", r"unapređujem"), ("zvezdic", r"zvezdic"), ("recenzij", r"recenzij"),
)
VIBER = "Viber/Whatsapp"
SENDER = "pravim sajtove za lokalne firme"
SENDER_VIBER = "pravim sajtove za lokalne biznise"
_SENDER_RULE = (
    'Sender sentence, word for word: "{line}". Never add services to it (no "online zakazivanje", '
    '"i održavanje", "za ordinacije" or anything else).'
)


def _reviews_rule(lead: Lead, review_strong: int | None) -> str:
    """A review claim ("dosta ocena") only when the lead has at least the market's
    review_strong reviews; the validator enforces the same threshold."""
    if review_strong is not None and (lead.review_count or 0) >= review_strong:
        return (
            f" Google data for this business: rating {lead.rating}, {lead.review_count} reviews. "
            'You may mention it only as "dosta ocena"; never give numbers.'
        )
    return (
        ' Do NOT mention Google ratings or reviews at all (no "dosta ocena", no "dobre ocene"): there are too few '
        "to cite. Use photos or work from the operator's note or the profile facts for the observation, or leave it out."
    )

# city (lowercase, also unaccented and English spellings) -> locative after "u"; the model gets the
# form instead of declining the city itself
LOCATIVE = {
    "beograd": "Beogradu", "belgrade": "Beogradu", "novi sad": "Novom Sadu", "niš": "Nišu", "nis": "Nišu",
    "zemun": "Zemunu", "novi beograd": "Novom Beogradu", "zvezdara": "Zvezdari", "vračar": "Vračaru",
    "vracar": "Vračaru", "kragujevac": "Kragujevcu", "subotica": "Subotici", "šabac": "Šapcu",
    "sabac": "Šapcu", "čačak": "Čačku", "cacak": "Čačku", "pančevo": "Pančevu", "pancevo": "Pančevu",
    "kraljevo": "Kraljevu", "zrenjanin": "Zrenjaninu", "smederevo": "Smederevu", "valjevo": "Valjevu",
}


def locative(city: str) -> str:
    """The locative form of a known city ("Beograd" -> "Beogradu"), "" when it is not in the table.
    Only the part before a comma counts ("Beograd, Srbija")."""
    return LOCATIVE.get(city.split(",")[0].strip().lower(), "")


def _praise_rule(lead: Lead, niche: str) -> str:
    """The one praise / reason-for-writing rule for every non-Viber channel."""
    loc = locative(lead.location or "")
    if loc:
        opener = (
            f'"naišao sam na Vašu ordinaciju dok sam gledao {niche} u {loc}" (adapt the noun to the business: '
            f"ordinaciju, salon, servis...). Location (locative): {loc}; use exactly this form."
        )
    else:
        city = f" u {lead.location}" if lead.location else " u [grad]"
        opener = (
            f'"naišao sam na Vašu ordinaciju dok sam gledao {niche}{city}" (adapt the noun to the business: '
            "ordinaciju, salon, servis...; decline the city into the locative case; if unsure of the form, "
            "rephrase without the city)"
        )
    if lead.sm_audit:
        return (
            "Praise only what the operator's note says. The operator's note is first-hand and trusted: base the "
            "praise on it, do not mention that a note or audit exists. The operator's own wording sets the "
            'strength: "dobre slike" stays "dobre". Never invent details.'
        )
    return (
        "There is no operator's note: take the one praise point from the profile facts (pick the most "
        "concrete one: a service, a specialty, a description in their own words, a slogan) and name that fact in "
        "verify_note. If no fact gives anything concrete, do NOT use a generic compliment; open with a truthful "
        f"reason for writing instead: {opener}, and put \"{NO_DETAIL_NOTE}\" in verify_note. Never invent a "
        "detail the facts do not state."
    )


def _viber_redesign_rules(lead: Lead, reviews: str) -> list[str]:
    """Viber/WhatsApp for a lead that already has a site: found while searching
    their city, pitches a new look instead of a first site."""
    return [
        f'Format (follow the VOICE REFERENCES closely): "Pozdrav, naišao sam na vaš sajt dok sam tražio '
        f'[servise/radionice/studije...] u {lead.location or "[grad]"}. Ja sam Kristijan, pravim sajtove za '
        'lokalne biznise." then a paragraph: "Vidim da imate [one true observation], pa me zanima da li ste '
        'razmišljali o novom izgledu sajta." plus the benefit (clients can book / message / ask for an offer '
        'straight from the site while they work), then the line "Da li želite da vam pokažem besplatan primer '
        'kako bi izgledao novi sajt?", then the niche link line.',
        'Greeting "Pozdrav". Casing and the polite form follow the references (lowercase "vaš", "vam"). '
        "Latin script with diacritics. No emoji, no exclamation marks, no price, no superlatives.",
        "The observation must be true: \'lepe slike radova\' or \'dobre ocene\' only if the operator's note, the "
        "profile facts or the data below says so." + reviews,
        'Decline the city into the locative case after "u" ("u Beogradu", "u Nišu", "u Zemunu"), never the '
        "nominative. If unsure of the form, rephrase so the city is not needed.",
        "Never criticize their existing site (design, speed, age) and never mention Lighthouse numbers; only "
        "say a new look could help.",
        "Link: end with the niche link line only if its URL appears verbatim under a matching niche in the "
        "references; copy that URL exactly (no https). If no reference matches the trade, leave the link line "
        "out. Never invent a URL.",
        "Adapt the business noun and the benefit to the trade. Online booking only makes sense for trades that "
        "take appointments.",
    ]


def _viber_rules(lead: Lead, niche: str, review_strong: int | None = None) -> list[str]:
    """Viber/WhatsApp is a different format from the Instagram DM: it says where
    the number was found (Google Maps), names the benefit, offers a free example of
    their site and links the niche page. The Instagram rules forbid exactly these."""
    reviews = _reviews_rule(lead, review_strong)
    sender = _SENDER_RULE.format(line=SENDER_VIBER)
    if lead.domain:
        return _viber_redesign_rules(lead, reviews) + [sender]
    return [sender, 
        'Format (follow the VOICE REFERENCES closely): "Pozdrav, naišao sam na [vašu firmu/radionicu/servis...] '
        'na Google mapama. Ja sam Kristijan, pravim sajtove za lokalne biznise." then a paragraph with one '
        "concrete observation, the question whether they have thought about a website and the benefit "
        "(better Google position, more clients, clients can book / message / ask for an offer while they work), "
        'then the line "Da li želite da vam pošaljem primer vašeg sajta besplatno?", then the niche link line.',
        'Greeting "Pozdrav". Casing and the polite form follow the references (lowercase "vaš", "vam"). '
        "Latin script with diacritics. No emoji, no exclamation marks, no price, no superlatives.",
        "The observation must be true: use the operator's note, else the profile facts, for praise (\'dobre slike radova\'). "
        "If there is nothing concrete, use the plain wording from the references." + reviews,
        "Never write that you could not find their site or that they have none, and never criticize an "
        "existing site; only ask whether they have thought about a website. Never mention Lighthouse numbers.",
        "Adapt the business noun and the benefit to the trade (a workshop, a service, a studio, a shop). "
        "Online booking only makes sense for trades that take appointments.",
        "Link: end with the niche link line only if its URL appears verbatim under a matching niche in the "
        "references; copy that URL exactly. If no reference matches the trade, leave the link line out. "
        "Never invent a URL.",
    ]



def _call_rules(who: str, sender_rule: str, question_rule: str) -> list[str]:
    """Call script: two lines, the minute-ask and then the niche question, never nested."""
    return [
        'Format: a call script of exactly two lines. Line 1: "Dobar dan, ovde Kristijan, ' + who + '. Imate li '
        'minut za jedno kratko pitanje?" Line 2: "Ako da: " followed by the question. Nothing else: no praise, '
        "no reason for writing, no business name, no closing.",
        sender_rule,
        question_rule + ' Put it after "Ako da:" as one plain question; never nest a question inside another.',
        'Serbian, Latin script with diacritics. Polite "Vi" form, always capitalized: Vaš, Vam, Vas. No emoji, '
        "no exclamation marks, no price, no link. Never mention Google ratings or reviews, Lighthouse numbers, "
        "or that their site is missing or bad.",
    ]


def prompt_rules(
    lead: Lead, channel: str, outreach: dict, niche: str, question_rule: str, offer: str,
    review_strong: int | None = None, sender_line: str = "",
) -> list[str]:
    if channel == VIBER:
        return _viber_rules(lead, niche, review_strong)  # its own format: own closing offer and link line
    is_dm = channel not in ("Email", "Call")
    greeting = "Pozdrav" if is_dm else "Dobar dan, ovde Kristijan"
    place = "stranicu" if channel == "Facebook" else "profil"
    audit = offer == "audit"
    closing = (
        "[one offer phrased as a question]?\" 2-3 sentences, the offer is always last"
        if audit else "[one question]?\" 2-3 sentences, the question is always last, and only ONE easy question"
    )
    if sender_line:  # the niche's own clause: a statement, then the question as its own sentence
        structure = (
            "Structure for a DM: \"Pozdrav, naišao sam na Vaš " + place + " i [concrete praise]. Ja sam Kristijan, "
            + sender_line + ". " + closing + "."
        )
        sender_rule = (
            f'The sender sentence is word for word "Ja sam Kristijan, {sender_line}", never add anything to it '
            "(no extra services, no \"online zakazivanje\")."
        )
        who = sender_line
    else:
        structure = (
            "Structure for a DM: \"Pozdrav, naišao sam na Vaš " + place + " i [concrete praise]. Ja sam Kristijan, "
            "pravim sajtove za lokalne firme, pa me zanima " + closing + "."
        )
        sender_rule = _SENDER_RULE.format(line=SENDER) + ' Never "pravim i unapređujem".'
        who = SENDER
    if channel == "Call":
        return _call_rules(who, sender_rule, question_rule)
    rules = [
        structure,
        f'Greeting: "{greeting}". ' + sender_rule,
        "Tone: natural, spoken, warm, modest, curious. Not an ad, not a template. The question sounds like "
        "genuine interest. No emoji, no exclamation marks, no superlatives, no sales phrases, no price, "
        "no offer of services" + (" other than the one audit offer." if audit else "."),
        'Serbian, Latin script with diacritics (even if the company name is Cyrillic). Polite "Vi" form, '
        'always capitalized: Vaš, Vam, Vas, Vaši. Avoid "Vam" and "Vas" in the same sentence '
        '("kako Vam novi klijenti najčešće stižu?" or "kako novi klijenti najčešće dolaze do Vas?").',
        _praise_rule(lead, niche),
        "Never mention the Google rating or review count. Never write that you could not find their site or "
        "that they have none; a gap in the website is surfaced only through the question. Never criticize the "
        "design, speed or age of an existing site. Never mention Lighthouse numbers or audit scores.",
        "Exception, friendly warning: ONLY if the operator's note or the audit notes state a concrete, checkable "
        'problem (bio link dead, site title "My WordPress", not mobile-friendly), state it as a helpful heads-up '
        'before the question ("Primetio sam da link u bio-u ne radi, pa sam hteo da Vas upozorim jer verovatno '
        'gubite klijente koji kliknu."), and tell the sender in verify_note to check it before sending.',
        question_rule,
    ]
    if channel == "Email":
        rules.append(
            'Format: first line "Subject: <short, specific>", blank line, then "Dobar dan, ovde Kristijan, '
            f'{who}..." with the one praise point and the question, body of 70-110 '
            'words, a one-line opt-out ("Ako Vam ovo nije od interesa, slobodno mi recite i neću Vam više '
            f'pisati."), then the signature "{outreach["signature"]}".'
        )
    elif channel == "Facebook":
        rules.append('Facebook posts reach a page admin: after the question add a short line asking to pass the message to the owner if someone else reads it.')
    return rules


RULES = Rules(
    language="sr",
    system=SYSTEM,
    banned=BANNED,
    # the Viber format offers a free example and cites Google reviews
    channel_allowed={VIBER: ("besplatno", "recenzij")},
    script_re=r"[Ѐ-ӿ]",
    script_problem="contains Cyrillic; use Latin script",
    greetings={"": "Pozdrav", "Email": "Dobar dan", "Call": "Dobar dan"},
    rating_re=r"\bocen\w*",  # "ocena", "ocene"; not "procena"
    rating_allowed=(VIBER,),
    review_labels=("recenzij",),
    sender_lines={"": (SENDER,), VIBER: (SENDER_VIBER,)},
    max_questions=1,
    no_links=True,
    link_allowed_channels=(VIBER,),  # the Viber format ends with the niche link line
    # lowercase forms only; the capitalized Vaš / Vam / Vas never match (case-sensitive)
    vi_re=r"\b(?:vaš|vaša|vaše|vašu|vašem|vašeg|vaši|vaših|vam|vas)\b",
    vi_problem="use capitalized Vi forms (Vaš, Vam, Vas)",
    vi_exempt=(VIBER,),
    max_questions_by_channel={"Call": 2},  # "Imate li minut…?" + "Ako da: <question>?"
    prompt_rules=prompt_rules,
    connection_note_rule=(
        'Connection note: one or two sentences, max 300 characters, starts with "Pozdrav", says where you '
        "found the business and gives the sender sentence (\"Ja sam Kristijan, <what you do>\"), no pitch, "
        "no question needed."
    ),
)
