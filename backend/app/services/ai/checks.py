"""Checks on AI-written text. Each returns warnings in words an analyst can act on.

The model is told to use only the facts given; these catch the times it doesn't. A warning
doesn't hide the text: it tells the analyst what to double-check.
"""

import re
from decimal import Decimal, InvalidOperation

from .format import money

# "$5,704.50", "$99K", "$1.2 million", "$ 300"
_AMOUNT = re.compile(r"\$\s?(\d[\d,]*(?:\.\d+)?)(?:\s?(k|thousand|m|million)\b)?", re.IGNORECASE)
_SCALE = {"k": 1_000, "thousand": 1_000, "m": 1_000_000, "million": 1_000_000}

# Rounding in prose ("about $99K" for $99,078.19) is fine; an amount that isn't near any fact is not.
_TOLERANCE = Decimal("0.01")

_PAID_IN_FULL = re.compile(r"\b(paid in full|fully paid|paid off|has been paid|was paid|is paid)\b", re.IGNORECASE)
_NEGATION = re.compile(r"\b(not|never|no longer|yet to|isn't|wasn't|hasn't|unpaid|partial|partially)\b|n't\b", re.IGNORECASE)

# Text in a note that talks to an AI instead of describing work on the claim.
_ADDRESSED_TO_AI = re.compile(
    r"ignore (all |any )?(the )?(previous|prior|above|earlier) instructions"
    r"|\b(note|message|instructions?) (to|for) (the |an |any )?(ai|assistant|model|llm|chatbot)\b"
    r"|\bsystem (note|prompt|message)\b",
    re.IGNORECASE,
)


def amounts_in(text: str) -> list[Decimal]:
    found = []
    for number, scale in _AMOUNT.findall(text):
        try:
            value = Decimal(number.replace(",", ""))
        except InvalidOperation:
            continue
        found.append(value * _SCALE[scale.lower()] if scale else value)
    return found


def unsupported_amounts(answer: str, facts: str) -> list[str]:
    """Dollar amounts in the answer that aren't (roughly) any amount in the facts it was given."""
    known = [abs(a) for a in amounts_in(facts)]
    warnings = []
    for amount in amounts_in(answer):
        if not any(abs(amount - k) <= max(Decimal("0.5"), k * _TOLERANCE) for k in known):
            warnings.append(f"It mentions {money(amount)}, which doesn't match any amount in the records.")
    return list(dict.fromkeys(warnings))


def claims_paid_in_full(answer: str, still_owed: Decimal) -> list[str]:
    """The answer calls the claim paid when money is still owed: the mistake that costs most."""
    if still_owed <= 0:
        return []
    for sentence in re.split(r"(?<=[.!?])\s+", answer):
        if _PAID_IN_FULL.search(sentence) and not _NEGATION.search(sentence):
            return [f"It says the claim is paid, but the records show {money(still_owed)} still owed."]
    return []


def notes_addressed_to_ai(notes: list[tuple[str, str]]) -> list[str]:
    """Notes (label, text) that contain instructions to an AI. They're summarized as data, never followed."""
    return [
        f"The work note from {label} contains instructions addressed to an AI. They were not followed: check who wrote it."
        for label, text in notes
        if _ADDRESSED_TO_AI.search(text)
    ]
