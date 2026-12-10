"""Versioned idempotent database schema migrations."""

from datetime import datetime, timezone
from typing import Callable, List, Tuple

from sqlalchemy import Engine, inspect, select
from sqlalchemy.orm import Session

from backend.app.db.models import Base, SchemaMigrationRow

MIGRATIONS: List[Tuple[str, str, Callable[[Engine], None]]] = []


def _v1_initial_schema(engine: Engine) -> None:
    Base.metadata.create_all(bind=engine)


MIGRATIONS.append(
    ("001_initial_schema", "Create core Ripple-Rescue operational tables", _v1_initial_schema)
)


def run_migrations(engine: Engine) -> List[str]:
    """Ensure schema_migrations exists and apply any pending migrations safely."""
    inspector = inspect(engine)
    if not inspector.has_table("schema_migrations"):
        Base.metadata.create_all(bind=engine)

    applied_now: List[str] = []
    with Session(engine) as session:
        existing = set(session.scalars(select(SchemaMigrationRow.version)).all())
        for version, description, fn in MIGRATIONS:
            if version in existing:
                continue
            fn(engine)
            session.add(
                SchemaMigrationRow(
                    version=version,
                    description=description,
                    applied_at=datetime.now(timezone.utc).isoformat(),
                )
            )
            applied_now.append(version)
        session.commit()
    return applied_now
