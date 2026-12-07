"""Work entries: calls, emails, chats and notes. See DECISIONS.md, "Corrections" and "activities.csv".

- New entries are a Call, Email, Chat or Note, dated today or earlier.
- Logging an entry can also set the claim's next follow-up; the entry records that it did.
- Correcting an entry keeps the earlier version, who wrote it and who replaced it. Nothing is deleted.
- Analysts correct their own entries and imported ones (whose authors aren't users). Another
  analyst's entry is theirs to correct.
- Entries never change a claim's money or status. Logging work on a closed claim is allowed.
"""

from datetime import date

from sqlalchemy.orm import Session

from ..models import Activity, ActivityRevision, Claim, User, utcnow
from ..schemas import ActivityCreate, ActivityOut, ActivityUpdate, ActivityVersionOut
from . import audit, rules
from .claims import get_claim
from .errors import Conflict, Forbidden, NotFound, RuleViolation

ACTIVITY_TYPES = ["Call", "Email", "Chat", "Note"]


def _clean(type_: str, activity_date: date, text: str, today: date) -> tuple[str, str]:
    if type_ not in ACTIVITY_TYPES:
        raise RuleViolation("Choose Call, Email, Chat or Note")
    if activity_date > today:
        raise RuleViolation("The date can't be in the future")
    if activity_date < rules.EARLIEST_PLAUSIBLE_DATE:
        raise RuleViolation("The date is too far in the past")
    text = text.strip()
    if not text:
        raise RuleViolation("Write what happened")
    return type_, text


def add_activity(db: Session, claim_id: int, entry: ActivityCreate, user: User, today: date) -> Activity:
    claim = get_claim(db, claim_id)
    type_, text = _clean(entry.type, entry.activity_date, entry.text, today)
    if entry.next_follow_up is not None and entry.next_follow_up < today:
        raise RuleViolation("The next follow-up date can't be in the past")

    activity = Activity(
        account_id=claim.account_id,
        claim_number=claim.claim_number,
        claim_id=claim.id,
        activity_date=entry.activity_date,
        type=type_,
        author=user.display_name,
        text=text,
        source="app",
        created_by_id=user.id,
        follow_up_set_to=entry.next_follow_up,
    )
    if entry.next_follow_up is not None:
        claim.next_follow_up = entry.next_follow_up
    db.add(activity)
    audit.record(db, audit.ACTIVITY_ADDED, user, claim.id)
    db.commit()
    return activity


def can_edit(activity: Activity, user: User) -> bool:
    return activity.source == "import" or activity.created_by_id == user.id


def correct_activity(db: Session, claim_id: int, activity_id: int, change: ActivityUpdate, user: User, today: date) -> Activity:
    activity = db.get(Activity, activity_id)
    if activity is None or activity.claim_id != claim_id:
        raise NotFound("Entry not found")
    if not can_edit(activity, user):
        raise Forbidden(f"Only {activity.author} can correct this entry. Add a new entry instead.")
    if change.expected_revision != activity.revision:
        raise Conflict("Someone corrected this entry while you were editing it. Reload and try again.")
    type_, text = _clean(change.type, change.activity_date, change.text, today)
    if (type_, change.activity_date, text) == (activity.type, activity.activity_date, activity.text):
        raise RuleViolation("Nothing was changed")

    # Keep the version being replaced, exactly as it was.
    db.add(ActivityRevision(
        activity_id=activity.id,
        revision=activity.revision,
        type=activity.type,
        activity_date=activity.activity_date,
        text=activity.text,
        written_by=_current_writer(db, activity),
        written_at=activity.edited_at or activity.created_at,
        replaced_by_id=user.id,
    ))
    activity.type = type_
    activity.activity_date = change.activity_date
    activity.text = text
    activity.revision += 1
    activity.edited_at = utcnow()
    activity.edited_by_id = user.id
    audit.record(db, audit.ACTIVITY_CORRECTED, user, claim_id)
    db.commit()
    return activity


def _current_writer(db: Session, activity: Activity) -> str:
    if activity.edited_by_id:
        editor = db.get(User, activity.edited_by_id)
        return editor.display_name if editor else "Unknown"
    return activity.author


def list_activities(db: Session, claim: Claim, user: User) -> list[ActivityOut]:
    """The claim's entries, newest first, each with its earlier versions."""
    activities = (
        db.query(Activity)
        .filter_by(claim_id=claim.id)
        .order_by(Activity.activity_date.desc(), Activity.created_at.desc(), Activity.id.desc())
        .all()
    )
    ids = [a.id for a in activities]
    revisions: dict[int, list[ActivityRevision]] = {}
    for revision in (
        db.query(ActivityRevision).filter(ActivityRevision.activity_id.in_(ids)).order_by(ActivityRevision.revision.desc())
    ):
        revisions.setdefault(revision.activity_id, []).append(revision)
    user_ids = {a.edited_by_id for a in activities} | {r.replaced_by_id for rs in revisions.values() for r in rs}
    names = {u.id: u.display_name for u in db.query(User).filter(User.id.in_(user_ids - {None}))}

    return [
        ActivityOut(
            id=a.id,
            type=a.type,
            activity_date=a.activity_date,
            text=a.text,
            author=a.author,
            imported=a.source == "import",
            created_at=a.created_at,
            revision=a.revision,
            edited_at=a.edited_at,
            edited_by=names.get(a.edited_by_id) if a.edited_by_id else None,
            follow_up_set_to=a.follow_up_set_to,
            can_edit=can_edit(a, user),
            earlier_versions=[
                ActivityVersionOut(
                    revision=r.revision, type=r.type, activity_date=r.activity_date, text=r.text,
                    written_by=r.written_by, written_at=r.written_at,
                    replaced_by=names.get(r.replaced_by_id, "Unknown"), replaced_at=r.replaced_at,
                )
                for r in revisions.get(a.id, [])
            ],
        )
        for a in activities
    ]
