"""State shared by the importers while one file is processed."""

from dataclasses import dataclass, field
from datetime import date, datetime

from sqlalchemy.orm import Session

from ...models import Account, Claim, ImportBatch
from .report import FileReport


@dataclass
class ImportContext:
    db: Session
    batch: ImportBatch
    report: FileReport
    now: datetime  # naive UTC; pinned in tests
    today: date  # Central time
    _hospitals: set[str] | None = None
    _claims: dict[tuple[str, str], Claim | None] = field(default_factory=dict)

    def hospital_exists(self, account_id: str) -> bool:
        if self._hospitals is None:
            self._hospitals = {a for (a,) in self.db.query(Account.account_id)}
        return account_id in self._hospitals

    def find_claim(self, account_id: str, claim_number: str) -> Claim | None:
        """Claims are identified by hospital AND claim number: 7837256 exists at two hospitals."""
        key = (account_id, claim_number)
        if key not in self._claims:
            self._claims[key] = self.db.query(Claim).filter_by(account_id=account_id, claim_number=claim_number).first()
        return self._claims[key]

    def remember_claim(self, claim: Claim) -> None:
        self._claims[(claim.account_id, claim.claim_number)] = claim
