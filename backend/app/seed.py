from sqlalchemy import select
from sqlalchemy.orm import Session

from .models import Organization, Project


def seed(db: Session) -> None:
    """Idempotently create the hardcoded org and a couple of projects."""
    if db.execute(select(Organization)).first() is not None:
        return

    org = Organization(name="Acme Inc")
    db.add(org)
    db.flush()
    db.add_all(
        [
            Project(org_id=org.id, name="Summer Campaign"),
            Project(org_id=org.id, name="Product Launch"),
        ]
    )
    db.commit()
