from datetime import datetime
from typing import Literal

from sqlalchemy import select, update
from sqlalchemy.orm import Session

from app.db.models import GoogleIdentity, Role, StaffAccessEvent, User, UserSession


def verified_staff_candidate(db: Session, email: str) -> User | None:
    return db.scalar(select(User).join(GoogleIdentity, GoogleIdentity.user_id == User.id).where(
        User.email == email.strip().lower(), User.is_active.is_(True),
    ).with_for_update())


def change_staff_role(
    db: Session,
    user: User,
    role: Literal["admin", "shopkeeper", "customer"],
    event: str,
    actor_id: int | None,
) -> None:
    previous_role = user.role
    if previous_role == role:
        return
    user.role = role
    db.execute(update(UserSession).where(
        UserSession.user_id == user.id, UserSession.revoked_at.is_(None),
    ).values(revoked_at=datetime.utcnow()))
    db.add(StaffAccessEvent(
        actor_user_id=actor_id, subject_user_id=user.id, event=event,
        previous_role=previous_role, new_role=role,
    ))


def bootstrap_admin(db: Session, email: str) -> None:
    # The migration provisions this lock row. A write lock also serializes SQLite callers.
    locked = db.execute(update(Role).where(Role.name == "admin").values(name=Role.name)).rowcount
    if locked != 1:
        raise ValueError("Apply the staff role migration before provisioning the first Admin")
    if db.scalar(select(User.id).where(User.role == "admin", User.is_active.is_(True)).limit(1)):
        raise ValueError("An active Admin already exists")
    user = verified_staff_candidate(db, email)
    if user is None:
        raise ValueError("Sign in with Google using the intended Admin account first")
    change_staff_role(db, user, "admin", "ADMIN_BOOTSTRAPPED", actor_id=None)
    db.commit()
