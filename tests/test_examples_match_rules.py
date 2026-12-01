"""The shipped examples files (config/outreach.{sr,en}.md) must pass the validator they teach:
every clinic Instagram, Facebook, warning, audit-offer (and clinic Email) message is checked
with the niche sender clause from niches/dental-sr.yaml / dental-uae.yaml. Paragraphs with a
{slot} are templates, not messages, and are skipped."""

import re
from pathlib import Path

import pytest

from pipeline.drafting import drafter, rules_en, rules_sr
from pipeline.drafting.rules import validate_message
from pipeline.niche import load_niche_file

ROOT = Path(__file__).resolve().parent.parent
LANGS = {
    "sr": ("config/outreach.sr.md", "niches/dental-sr.yaml", rules_sr.RULES, "Pozdrav"),
    "en": ("config/outreach.en.md", "niches/dental-uae.yaml", rules_en.RULES, "Hi"),
}


def _clinic(heading: str) -> bool:
    return any("clinic" in a or "ordinacija" in a for a in drafter._aliases(heading))


def _paragraphs(body: str, greeting: str) -> list[str]:
    body = re.sub(r"<!--.*?-->", "", body, flags=re.DOTALL)
    return [p.strip() for p in re.split(r"\n\s*\n", body) if p.strip().startswith(greeting)]


def _call_paragraphs(body: str) -> list[str]:
    body = re.sub(r"<!--.*?-->", "", body, flags=re.DOTALL)
    return [p.strip() for p in re.split(r"\n\s*\n", body) if p.strip()]


def _messages(text: str, greeting: str) -> list[tuple[str, str]]:
    """(channel, message) for every clinic message the regression covers."""
    _, sections = drafter._split(text, "##")
    out = []
    for heading, body in sections:
        h = heading.lower()
        if h.startswith("instagram (dm)"):
            subs = drafter._split(body, "###")[1] if "###" in body else [("", body)]
            for sub_heading, sub_body in subs:
                if h == "instagram (dm)" and not _clinic(sub_heading):
                    continue
                out += [("Instagram", p) for p in _paragraphs(sub_body, greeting)]
        elif h == "facebook":
            for sub_heading, sub_body in drafter._split(body, "###")[1]:
                if _clinic(sub_heading):
                    out += [("Facebook", p) for p in _paragraphs(sub_body, greeting)]
        elif h in ("sms / call", "call"):
            out += [("Call", clean) for clean in _call_paragraphs(body)]
        elif h == "email":
            for sub_heading, sub_body in drafter._split(body, "###")[1]:
                if _clinic(sub_heading):
                    clean = re.sub(r"<!--.*?-->", "", sub_body, flags=re.DOTALL).strip()
                    out.append(("Email", clean))
    return out


@pytest.mark.parametrize("lang", ["sr", "en"])
def test_every_clinic_example_passes_the_validator(lang):
    path, niche_path, rules, greeting = LANGS[lang]
    clause = load_niche_file(ROOT / niche_path).sender_line
    messages = [
        (channel, msg) for channel, msg in _messages((ROOT / path).read_text(encoding="utf-8"), greeting)
        if "{" not in msg
    ]
    assert len(messages) >= 7, "the regression found too few examples to mean anything"
    failures = {
        msg[:70]: problems for channel, msg in messages
        if (problems := validate_message(
            msg, channel, rules, sender_line=clause if channel != "Call" or clause in msg else ""))
    }
    assert not failures


def test_the_instagram_clinic_examples_use_the_niche_clause_and_cover_each_section():
    for lang, count in (("sr", 5), ("en", 3)):
        path, niche_path, _, greeting = LANGS[lang]
        clause = load_niche_file(ROOT / niche_path).sender_line
        msgs = _messages((ROOT / path).read_text(encoding="utf-8"), greeting)
        insta = [m for c, m in msgs if c == "Instagram"]
        assert len(insta) == count + (2 if lang == "sr" else 1) + 2  # clinic examples + warnings + audit offers
        assert all(clause in m for m in insta)


@pytest.mark.parametrize("lang,minute,then", [("sr", "Imate li minut za jedno kratko pitanje?", "Ako da: "),
                                              ("en", "Do you have a minute for one quick question?", "If yes: ")])
def test_call_examples_are_two_lines_minute_ask_then_the_question(lang, minute, then):
    path, _, _, greeting = LANGS[lang]
    calls = [m for c, m in _messages((ROOT / path).read_text(encoding="utf-8"), greeting) if c == "Call"]
    assert len(calls) >= 2
    for call in calls:
        first, second = call.split("\n")  # exactly two lines
        assert first.endswith(minute) and second.startswith(then)
        assert call.count("?") == 2


def test_call_validator_allows_two_questions_but_not_three():
    from pipeline.drafting.rules import validate_message as v

    two = "Dobar dan, ovde Kristijan, pravim sajtove za lokalne firme. Imate li minut?\nAko da: kako Vam stižu klijenti?"
    assert v(two, "Call", rules_sr.RULES) == []
    assert any("3 questions" in p for p in v(two + " Zašto?", "Call", rules_sr.RULES))
    assert any("2 questions" in p for p in v(two, "Instagram", rules_sr.RULES))
