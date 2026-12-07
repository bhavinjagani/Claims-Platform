"""What an import did, in a form an analyst can read."""

from collections import Counter
from dataclasses import dataclass, field

# A big broken file shouldn't produce a 10,000-line response. Counts stay exact.
MAX_MESSAGES = 200


@dataclass
class RowMessage:
    row: int | None  # spreadsheet row number (the header is row 1); None for the whole file
    message: str


@dataclass
class FileReport:
    filename: str
    kind: str | None = None
    batch_id: int | None = None
    counts: Counter = field(default_factory=Counter)
    errors: list[RowMessage] = field(default_factory=list)
    warnings: list[RowMessage] = field(default_factory=list)
    error_count: int = 0
    warning_count: int = 0

    @property
    def failed(self) -> bool:
        """The whole file was refused (unreadable, wrong columns, or crashed)."""
        return self.batch_id is None and self.error_count > 0

    def error(self, row: int | None, message: str) -> None:
        """A row (or the file) that was not imported."""
        self.error_count += 1
        if row is not None:
            self.counts["rejected"] += 1
        if len(self.errors) < MAX_MESSAGES:
            self.errors.append(RowMessage(row, message))

    def warn(self, row: int | None, message: str) -> None:
        """A row that was imported, with something the analyst should know."""
        self.warning_count += 1
        if len(self.warnings) < MAX_MESSAGES:
            self.warnings.append(RowMessage(row, message))
