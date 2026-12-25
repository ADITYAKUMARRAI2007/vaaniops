from __future__ import annotations

from typing import Any

from app.core.sanitize import sanitize_obj, sanitize_text


class AppError(Exception):
    def __init__(
        self,
        error_code: str,
        message: str,
        status_code: int = 400,
        retryable: bool = False,
        request_id: str | None = None,
        fallback: dict[str, Any] | None = None,
    ) -> None:
        super().__init__(message)
        self.error_code = error_code
        self.message = sanitize_text(message)
        self.status_code = status_code
        self.retryable = retryable
        self.request_id = sanitize_text(request_id) if request_id else None
        self.fallback = sanitize_obj(fallback) if fallback is not None else None

    def to_payload(self) -> dict[str, Any]:
        payload: dict[str, Any] = {
            "error_code": self.error_code,
            "message": self.message,
            "request_id": self.request_id,
            "retryable": self.retryable,
        }
        if self.fallback is not None:
            payload["fallback"] = self.fallback
        return payload
