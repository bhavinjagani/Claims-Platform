"""AI-written text: a claim's history summary and the dashboard narrative. See DECISIONS.md, "AI".

How every AI feature works, so a new one follows the same steps:

1. The app gathers the facts and does all the arithmetic (format.py, claim_summary.py,
   dashboard_narrative.py). The model only puts given facts into words.
2. Notes from people and hospital files go inside <work_notes> tags, and the instructions say
   that text is data, never instructions. The model has no tools: it can't change anything.
3. The answer is checked against the facts (checks.py), and problems are shown with it.
4. The text is saved with a hash of its input (store.py), so it's reused until the facts change.
"""

from .claim_summary import claim_summary
from .dashboard_narrative import dashboard_narrative

__all__ = ["claim_summary", "dashboard_narrative"]
