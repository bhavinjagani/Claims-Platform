"""Saved AI text: reuse it while its input is unchanged, write a new one only when asked."""

import hashlib
from collections.abc import Callable

from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from ...config import settings
from ...models import AiText, User, utcnow
from ...schemas import AiTextOut
from .. import llm


def input_hash(system: str, prompt: str) -> str:
    return hashlib.sha256("\0".join([settings.llm_model, system, prompt]).encode()).hexdigest()


def saved_or_written(
    db: Session,
    subject: str,
    system: str,
    prompt: str,
    check: Callable[[str], list[str]],
    user: User,
    write: bool,
) -> AiTextOut:
    """The saved text for `subject`, marked stale if its input changed.

    With write=True, asks the model for a new text unless the saved one is still current, so
    two analysts opening the same claim don't pay for two model calls.
    """
    current = input_hash(system, prompt)
    saved = db.query(AiText).filter_by(subject=subject).first()
    if saved is not None and (saved.input_hash == current or not write):
        return _out(saved, stale=saved.input_hash != current)
    if not write:
        return AiTextOut()

    text = llm.complete(system, prompt)
    values = dict(input_hash=current, text=text, warnings=check(text), model=settings.llm_model,
                  created_by_id=user.id, created_at=utcnow())
    if saved is None:
        saved = AiText(subject=subject, **values)
        db.add(saved)
    else:
        for key, value in values.items():
            setattr(saved, key, value)
    try:
        db.commit()
    except IntegrityError:
        # Someone else saved a text for this subject at the same moment: theirs is as good.
        db.rollback()
        saved = db.query(AiText).filter_by(subject=subject).one()
    return _out(saved, stale=saved.input_hash != current)


def _out(saved: AiText, stale: bool) -> AiTextOut:
    return AiTextOut(text=saved.text, warnings=saved.warnings, model=saved.model, generated_at=saved.created_at, stale=stale)
