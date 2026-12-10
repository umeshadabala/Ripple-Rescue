"""Persistence repository protocol allowing SQLite/PostgreSQL or Firestore backends."""

from typing import List, Optional, Protocol

from backend.app.db.database import PersistedSnapshot
from backend.app.models.domain import AuditLogEntry


class PersistenceRepository(Protocol):
    """Typed storage interface implemented by DatabaseRepository and FirestoreRepository."""

    @property
    def backend_label(self) -> str: ...

    def load_snapshot(self) -> Optional[PersistedSnapshot]: ...

    def save_snapshot(self, snapshot: PersistedSnapshot) -> None: ...

    def list_audit_logs_paginated(
        self, limit: int = 20, offset: int = 0
    ) -> List[AuditLogEntry]: ...
