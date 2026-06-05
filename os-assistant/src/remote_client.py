from __future__ import annotations

import json
import os
from urllib.parse import urlparse
from typing import Any
from urllib import error, request

from src.errors import ConfigurationError, RAGError, SessionNotFoundError, StrictModeUnavailableError
from src.schemas import (
    CatalogLabsResponse,
    CreateSessionResponse,
    InstructorAnalyticsResponse,
    SessionRecord,
    TeacherConfigPayload,
    TurnRecord,
    UserLearningProfile,
)


def resolve_remote_base_url(explicit: str | None = None, *, env_names: tuple[str, ...] = ("RAG_API_BASE_URL",)) -> str | None:
    value = (explicit or "").strip()
    if not value:
        for env_name in env_names:
            value = os.getenv(env_name, "").strip()
            if value:
                break
    return value.rstrip("/") if value else None


class RemoteTeachingAssistantClient:
    def __init__(self, base_url: str, timeout: float = 180.0) -> None:
        self.base_url = base_url.rstrip("/")
        self.timeout = timeout
        self._opener = self._build_opener()

    def _build_opener(self):
        parsed = urlparse(self.base_url)
        host = (parsed.hostname or "").lower()
        if host in {"127.0.0.1", "localhost", "::1"}:
            return request.build_opener(request.ProxyHandler({}))
        return request.build_opener()

    def _request(self, method: str, path: str, payload: dict[str, Any] | None = None) -> Any:
        data = json.dumps(payload).encode("utf-8") if payload is not None else None
        req = request.Request(
            f"{self.base_url}{path}",
            data=data,
            method=method,
            headers={"Content-Type": "application/json"},
        )
        try:
            with self._opener.open(req, timeout=self.timeout) as resp:
                body = resp.read().decode("utf-8")
                return json.loads(body) if body else {}
        except error.HTTPError as exc:
            body = exc.read().decode("utf-8")
            detail = body or f"HTTP {exc.code} from {self.base_url}{path}"
            try:
                parsed = json.loads(body) if body else {}
                if isinstance(parsed, dict):
                    detail = str(parsed.get("detail", detail)) or detail
            except Exception:
                pass
            if exc.code == 404:
                raise SessionNotFoundError(detail) from exc
            if exc.code == 503:
                raise StrictModeUnavailableError(detail) from exc
            if exc.code >= 500:
                raise ConfigurationError(detail) from exc
            raise RAGError(detail) from exc
        except error.URLError as exc:
            parsed = urlparse(self.base_url)
            host = parsed.hostname or self.base_url
            port = parsed.port or (443 if parsed.scheme == "https" else 80)
            if host in {"127.0.0.1", "localhost", "::1"}:
                raise RAGError(
                    f"remote api unavailable: cannot reach local API at {host}:{port}; start it with `make run`"
                ) from exc
            raise RAGError(f"remote api unavailable: {exc.reason}") from exc

    def health(self) -> dict[str, Any]:
        payload = self._request("GET", "/healthz")
        return payload if isinstance(payload, dict) else {"status": "unknown"}

    def create_session(
        self,
        initial_message: str | None = None,
        *,
        user_id: str | None = None,
        variant: str | None = None,
    ) -> CreateSessionResponse:
        payload = self._request("POST", "/v1/sessions", {"initial_message": initial_message, "user_id": user_id, "variant": variant})
        return CreateSessionResponse.model_validate(payload)

    def get_session(self, session_id: str) -> SessionRecord:
        payload = self._request("GET", f"/v1/sessions/{session_id}")
        return SessionRecord.model_validate(payload)

    def list_sessions(self, *, limit: int = 20) -> list[SessionRecord]:
        payload = self._request("GET", f"/v1/sessions?limit={int(limit)}")
        return [SessionRecord.model_validate(item) for item in payload] if isinstance(payload, list) else []

    def patch_session_context(self, session_id: str, payload: dict[str, Any]) -> SessionRecord:
        response = self._request("PATCH", f"/v1/sessions/{session_id}/context", payload)
        return SessionRecord.model_validate(response)

    def post_message(self, session_id: str, message: str, *, variant: str | None = None) -> TurnRecord:
        payload = self._request("POST", f"/v1/sessions/{session_id}/messages", {"message": message, "variant": variant})
        return TurnRecord.model_validate(payload)

    def retrieve(
        self,
        question: str,
        *,
        top_k: int = 24,
        rerank_k: int = 8,
        user_id: str | None = None,
        variant: str | None = None,
    ) -> dict[str, Any]:
        payload = self._request(
            "POST",
            "/v1/tools/retrieve",
            {"question": question, "top_k": top_k, "rerank_k": rerank_k, "user_id": user_id, "variant": variant},
        )
        return payload if isinstance(payload, dict) else {}

    def get_user_memory(self, user_id: str) -> list[dict[str, Any]]:
        payload = self._request("GET", f"/v1/users/{user_id}/memory")
        return payload if isinstance(payload, list) else []

    def get_user_profile(self, user_id: str) -> UserLearningProfile:
        payload = self._request("GET", f"/v1/users/{user_id}/profile")
        return UserLearningProfile.model_validate(payload)

    def get_catalog_labs(self) -> CatalogLabsResponse:
        payload = self._request("GET", "/v1/catalog/labs")
        return CatalogLabsResponse.model_validate(payload)

    def get_instructor_analytics(self) -> InstructorAnalyticsResponse:
        payload = self._request("GET", "/v1/instructors/analytics")
        return InstructorAnalyticsResponse.model_validate(payload)

    def get_instructor_config(self) -> TeacherConfigPayload:
        payload = self._request("GET", "/v1/instructors/config")
        return TeacherConfigPayload.model_validate(payload)

    def patch_instructor_config(self, payload: dict[str, Any]) -> TeacherConfigPayload:
        response = self._request("PATCH", "/v1/instructors/config", payload)
        return TeacherConfigPayload.model_validate(response)
