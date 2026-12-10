"""Google Cloud Storage incident document repository with strict validation & signed URLs."""

import logging
import re
import uuid
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Dict, List, Literal, Optional, Tuple

from fastapi import HTTPException, status
from pydantic import BaseModel

from backend.app.core.config import Settings
from backend.app.gcp.cloud_logging import log_structured

logger = logging.getLogger("ripple_rescue.storage")

MAX_UPLOAD_BYTES = 5 * 1024 * 1024  # 5 MiB

ALLOWED_CONTENT_TYPES: Dict[str, str] = {
    "application/pdf": ".pdf",
    "text/plain": ".txt",
    "text/markdown": ".md",
    "application/json": ".json",
    "text/csv": ".csv",
    "image/png": ".png",
    "image/jpeg": ".jpg",
}

SAFE_FILENAME_RE = re.compile(r"[^A-Za-z0-9._-]+")


class IncidentDocumentRecord(BaseModel):
    document_id: str
    incident_id: str
    filename: str
    content_type: str
    size_bytes: int
    object_path: str
    uploaded_by: str
    uploaded_at: str
    storage_backend: Literal["google-cloud-storage", "local-private-vault"]
    signed_url: Optional[str] = None
    is_private: bool = True


class DocumentStorageService:
    """Stores incident reports, evidence, and exported briefings privately in GCS or local vault."""

    def __init__(self, settings: Settings, gcs_client: Any = None) -> None:
        self.settings = settings
        self._gcs_client = gcs_client
        self._records: Dict[str, IncidentDocumentRecord] = {}
        self._local_dir = Path(settings.local_documents_dir).resolve()

    @property
    def use_gcs(self) -> bool:
        return bool((self.settings.gcs_documents_bucket or "").strip())

    def _get_gcs_client(self) -> Any:
        if self._gcs_client is not None:
            return self._gcs_client
        import google.cloud.storage as storage

        self._gcs_client = storage.Client(project=self.settings.gcp_project_id or None)
        return self._gcs_client

    @staticmethod
    def sanitize_filename(raw_name: str) -> str:
        base = Path(raw_name).name
        cleaned = SAFE_FILENAME_RE.sub("_", base).strip("._")
        return cleaned[:80] or "document"

    @staticmethod
    def validate_upload(filename: str, content_type: str, data: bytes) -> Tuple[str, str]:
        if len(data) == 0:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Uploaded document is empty.",
            )
        if len(data) > MAX_UPLOAD_BYTES:
            raise HTTPException(
                status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
                detail=f"Document exceeds maximum allowed size ({MAX_UPLOAD_BYTES // (1024 * 1024)} MiB).",
            )
        normalized_mime = content_type.split(";")[0].strip().lower()
        if normalized_mime not in ALLOWED_CONTENT_TYPES:
            raise HTTPException(
                status_code=status.HTTP_415_UNSUPPORTED_MEDIA_TYPE,
                detail=(
                    f"Unsupported media type '{normalized_mime}'. Allowed: "
                    f"{sorted(ALLOWED_CONTENT_TYPES.keys())}."
                ),
            )
        safe_name = DocumentStorageService.sanitize_filename(filename)
        expected_ext = ALLOWED_CONTENT_TYPES[normalized_mime]
        if not safe_name.lower().endswith(expected_ext) and not (
            expected_ext == ".jpg" and safe_name.lower().endswith(".jpeg")
        ):
            safe_name = f"{safe_name}{expected_ext}"
        return safe_name, normalized_mime

    def upload_document(
        self,
        incident_id: str,
        filename: str,
        content_type: str,
        data: bytes,
        uploaded_by: str,
    ) -> IncidentDocumentRecord:
        safe_inc = re.sub(r"[^A-Za-z0-9_-]", "", incident_id) or "INC-GENERAL"
        safe_name, mime = self.validate_upload(filename, content_type, data)
        doc_id = f"DOC-{uuid.uuid4().hex[:10].upper()}"
        object_path = f"incidents/{safe_inc}/{doc_id}_{safe_name}"
        now_iso = datetime.now(timezone.utc).isoformat()

        if self.use_gcs:
            try:
                client = self._get_gcs_client()
                bucket = client.bucket(self.settings.gcs_documents_bucket)
                blob = bucket.blob(object_path)
                blob.upload_from_string(data, content_type=mime)

                signed_url: Optional[str] = None
                try:
                    signed_url = str(
                        blob.generate_signed_url(
                            version="v4",
                            expiration=timedelta(minutes=15),
                            method="GET",
                        )
                    )
                except Exception:
                    # Service account signing requires IAM SignBlob or private key; proxy endpoint still works
                    signed_url = None

                record = IncidentDocumentRecord(
                    document_id=doc_id,
                    incident_id=safe_inc,
                    filename=safe_name,
                    content_type=mime,
                    size_bytes=len(data),
                    object_path=object_path,
                    uploaded_by=uploaded_by,
                    uploaded_at=now_iso,
                    storage_backend="google-cloud-storage",
                    signed_url=signed_url,
                )
                self._records[doc_id] = record
                log_structured(
                    logger,
                    logging.INFO,
                    "Uploaded incident document to Cloud Storage",
                    document_id=doc_id,
                    incident_id=safe_inc,
                    size_bytes=len(data),
                )
                return record
            except Exception as exc:
                log_structured(
                    logger,
                    logging.WARNING,
                    "GCS upload failed; falling back to local private vault",
                    error=type(exc).__name__,
                )

        target_path = (self._local_dir / object_path).resolve()
        if not str(target_path).startswith(str(self._local_dir)):
            raise HTTPException(status_code=400, detail="Invalid object path.")
        target_path.parent.mkdir(parents=True, exist_ok=True)
        target_path.write_bytes(data)

        record = IncidentDocumentRecord(
            document_id=doc_id,
            incident_id=safe_inc,
            filename=safe_name,
            content_type=mime,
            size_bytes=len(data),
            object_path=object_path,
            uploaded_by=uploaded_by,
            uploaded_at=now_iso,
            storage_backend="local-private-vault",
            signed_url=f"/api/documents/{doc_id}/download",
        )
        self._records[doc_id] = record
        return record

    def list_documents(self, incident_id: Optional[str] = None) -> List[IncidentDocumentRecord]:
        items = list(self._records.values())
        if incident_id:
            items = [d for d in items if d.incident_id == incident_id]
        items.sort(key=lambda d: d.uploaded_at, reverse=True)
        return items

    def get_document_bytes(self, document_id: str) -> Tuple[IncidentDocumentRecord, bytes]:
        rec = self._records.get(document_id)
        if rec is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Document '{document_id}' not found.",
            )
        if rec.storage_backend == "google-cloud-storage":
            client = self._get_gcs_client()
            bucket = client.bucket(self.settings.gcs_documents_bucket)
            blob = bucket.blob(rec.object_path)
            content = bytes(blob.download_as_bytes())
            return rec, content

        target_path = (self._local_dir / rec.object_path).resolve()
        if not target_path.is_file() or not str(target_path).startswith(str(self._local_dir)):
            raise HTTPException(status_code=404, detail="Stored document object missing.")
        return rec, target_path.read_bytes()
