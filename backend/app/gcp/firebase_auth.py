"""Firebase Authentication verification and backend-enforced RBAC."""

import logging
from enum import Enum
from typing import Callable, Optional

from fastapi import Depends, HTTPException, Request, status
from pydantic import BaseModel

from backend.app.core.config import Settings, get_settings
from backend.app.gcp.cloud_logging import log_structured

logger = logging.getLogger("ripple_rescue.auth")


class UserRole(str, Enum):
    ADMIN = "admin"
    CONTROLLER = "controller"
    WAREHOUSE_OPERATOR = "warehouse_operator"
    RESPONDER = "responder"


class AuthenticatedUser(BaseModel):
    uid: str
    email: Optional[str] = None
    role: UserRole
    auth_source: str


class FirebaseAuthVerifier:
    """Verifies Firebase ID tokens via firebase-admin with safe dev fallback."""

    def __init__(self, settings: Settings) -> None:
        self.settings = settings
        self._app_initialized = False

    def _ensure_firebase_app(self) -> None:
        if self._app_initialized:
            return
        import firebase_admin

        if not firebase_admin._apps:
            options = (
                {"projectId": self.settings.firebase_project_id}
                if self.settings.firebase_project_id
                else None
            )
            firebase_admin.initialize_app(options=options)
        self._app_initialized = True

    def verify_bearer_token(self, token: str) -> AuthenticatedUser:
        """Validate a Firebase JWT ID token and extract role custom claim."""
        try:
            self._ensure_firebase_app()
            from firebase_admin import auth

            decoded = auth.verify_id_token(token, check_revoked=False)
            raw_role = str(decoded.get("role") or UserRole.RESPONDER.value).lower()
            try:
                role = UserRole(raw_role)
            except ValueError:
                role = UserRole.RESPONDER
            return AuthenticatedUser(
                uid=str(decoded.get("uid") or decoded.get("sub") or "firebase-user"),
                email=str(decoded.get("email")) if decoded.get("email") else None,
                role=role,
                auth_source="firebase-auth",
            )
        except Exception as exc:
            log_structured(
                logger,
                logging.WARNING,
                "Firebase token verification rejected",
                reason=type(exc).__name__,
            )
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Invalid or expired Firebase authentication token.",
                headers={"WWW-Authenticate": "Bearer"},
            ) from exc

    def authenticate_request(self, request: Request) -> AuthenticatedUser:
        """Authenticate an incoming HTTP request using Bearer token or explicit dev mode."""
        auth_header = request.headers.get("Authorization", "").strip()
        if auth_header.lower().startswith("bearer "):
            token = auth_header[7:].strip()
            if not token:
                raise HTTPException(
                    status_code=status.HTTP_401_UNAUTHORIZED,
                    detail="Empty Bearer token.",
                )
            return self.verify_bearer_token(token)

        if self.settings.auth_required:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Authentication required. Provide a Firebase ID Bearer token.",
                headers={"WWW-Authenticate": "Bearer"},
            )

        # Controlled non-production / local demo fallback
        if self.settings.allow_dev_role_headers:
            dev_role_raw = (
                request.headers.get("X-Dev-Role", UserRole.CONTROLLER.value).strip().lower()
            )
            dev_actor = request.headers.get("X-Dev-Actor", "local-operator").strip()[:64]
            try:
                dev_role = UserRole(dev_role_raw)
            except ValueError as exc:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail=f"Invalid X-Dev-Role '{dev_role_raw}'.",
                ) from exc
            return AuthenticatedUser(
                uid=dev_actor or "local-operator",
                role=dev_role,
                auth_source="local-dev-header",
            )

        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication credentials missing.",
        )


def get_current_user(
    request: Request,
    settings: Settings = Depends(get_settings),
) -> AuthenticatedUser:
    """FastAPI dependency returning authenticated user & role."""
    verifier: Optional[FirebaseAuthVerifier] = getattr(request.app.state, "auth_verifier", None)
    if verifier is None:
        verifier = FirebaseAuthVerifier(settings)
        request.app.state.auth_verifier = verifier
    return verifier.authenticate_request(request)


def require_roles(*allowed_roles: UserRole) -> Callable[[AuthenticatedUser], AuthenticatedUser]:
    """Enforce backend RBAC for sensitive operational endpoints."""

    def _dependency(
        user: AuthenticatedUser = Depends(get_current_user),
    ) -> AuthenticatedUser:
        if user.role not in allowed_roles:
            log_structured(
                logger,
                logging.WARNING,
                "RBAC authorization denied",
                uid=user.uid,
                user_role=user.role.value,
                required_roles=[r.value for r in allowed_roles],
            )
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=(
                    f"Role '{user.role.value}' is not authorised for this operation. "
                    f"Required: {[r.value for r in allowed_roles]}."
                ),
            )
        return user

    return _dependency
