"""Domain exceptions mapped to the frozen api-contract.json error envelope."""
from __future__ import annotations

from typing import Any, Dict, Optional


class AppError(Exception):
    """Base domain exception producing {"error": {"code", "message", "details"}}."""

    def __init__(
        self,
        code: str,
        message: str,
        status_code: int = 400,
        details: Optional[Dict[str, Any]] = None,
    ) -> None:
        super().__init__(message)
        self.code = code
        self.message = message
        self.status_code = status_code
        self.details = details if details is not None else {}

    def to_dict(self) -> Dict[str, Any]:
        """Serialize to the frozen error envelope."""
        return {
            "error": {
                "code": self.code,
                "message": self.message,
                "details": self.details,
            }
        }


class ForbiddenError(AppError):
    """HTTP 403 error for RBAC failures."""

    def __init__(self, message: str = "Forbidden", details: Optional[Dict[str, Any]] = None) -> None:
        super().__init__(code="FORBIDDEN", message=message, status_code=403, details=details)


class OutletNotAccessibleError(AppError):
    """HTTP 403 error when Row-Level Security blocks access to an outlet."""

    def __init__(self, outlet_id: str) -> None:
        super().__init__(
            code="OUTLET_NOT_ACCESSIBLE",
            message="Access denied by Row-Level Security: outlet is not assigned to your rep_id",
            status_code=403,
            details={"outlet_id": outlet_id},
        )


class NotFoundError(AppError):
    """HTTP 404 error for missing resources."""

    def __init__(self, message: str = "Resource not found", details: Optional[Dict[str, Any]] = None) -> None:
        super().__init__(code="NOT_FOUND", message=message, status_code=404, details=details)


class InvalidSchemeError(AppError):
    """HTTP 400 error for expired, channel-excluded, or threshold-unmet schemes."""

    def __init__(
        self,
        message: str = "Scheme expired, excluded for channel, or minimum quantity not met",
        details: Optional[Dict[str, Any]] = None,
    ) -> None:
        super().__init__(code="INVALID_SCHEME", message=message, status_code=400, details=details)


class ValidationDomainError(AppError):
    """HTTP 400 error for domain validation issues (e.g. insufficient stock)."""

    def __init__(self, code: str, message: str, details: Optional[Dict[str, Any]] = None) -> None:
        super().__init__(code=code, message=message, status_code=400, details=details)


class UnauthorizedError(AppError):
    """HTTP 401 error for invalid demo identity headers."""

    def __init__(self, message: str = "Invalid or unknown user identity", details: Optional[Dict[str, Any]] = None) -> None:
        super().__init__(code="UNAUTHORIZED", message=message, status_code=401, details=details)
