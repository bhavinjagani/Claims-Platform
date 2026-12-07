"""Removes patient identifiers from note text before it goes to the model.

Analysts sometimes write identifiers into notes ("Rep asked to verify patient PT-81019 DOB
10/28/1965, member ID MBR-472823"). A summary of the work never needs them, so they are
replaced with a placeholder. This is a safety net for the patterns we know, not a guarantee:
see DECISIONS.md, "AI".
"""

import re

_PATTERNS = [
    # The claim's own patient reference format, e.g. PT-81019
    (re.compile(r"\bPT-?\d+\b", re.IGNORECASE), "[patient]"),
    # Date of birth, in any date format that follows the label
    (re.compile(r"\b(DOB|D\.O\.B\.?|date of birth|born)\b[:\s]*[\d/.\-]+", re.IGNORECASE), r"\1 [removed]"),
    # Member, subscriber, policy and group IDs
    (re.compile(r"\b(member|subscriber|policy|group|insurance)(\s+(?:ID|id|number|no\.?|#))[:\s#]*[A-Z0-9][A-Z0-9\-]*", re.IGNORECASE),
     r"\1\2 [removed]"),
    (re.compile(r"\bMBR-?\d+\b", re.IGNORECASE), "[member ID]"),
    # Social Security numbers
    (re.compile(r"\b\d{3}-\d{2}-\d{4}\b"), "[removed]"),
]


def redact(text: str, patient_ref: str | None = None) -> str:
    if patient_ref:
        text = re.sub(re.escape(patient_ref), "[patient]", text, flags=re.IGNORECASE)
    for pattern, replacement in _PATTERNS:
        text = pattern.sub(replacement, text)
    return text
