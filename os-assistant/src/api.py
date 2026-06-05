from __future__ import annotations

from fastapi import FastAPI, HTTPException
from fastapi.responses import HTMLResponse

from src.assistant import TeachingAssistant
from src.errors import ConfigurationError, SessionNotFoundError, StrictModeUnavailableError
from src.schemas import (
    CatalogLabsResponse,
    CreateSessionRequest,
    CreateSessionResponse,
    InstructorAnalyticsResponse,
    MessageRequest,
    RetrieveRequest,
    SessionContextPatchRequest,
    SessionRecord,
    TeacherConfigPayload,
    TraceResponse,
    TurnRecord,
    UserLearningProfile,
)
from src.student_ui import render_student_app
from src.teacher_ui import render_teacher_dashboard
from src.tools import retrieve_tool


assistant = TeachingAssistant()
app = FastAPI(title="OS Teaching Assistant", version="1.0.0")


@app.on_event("startup")
def warm_runtime() -> None:
    assistant.prewarm()


@app.get("/", response_class=HTMLResponse)
def root() -> HTMLResponse:
    return HTMLResponse(render_student_app())


@app.get("/instructors", response_class=HTMLResponse)
def instructors() -> HTMLResponse:
    return HTMLResponse(render_teacher_dashboard())


@app.get("/healthz")
def healthz() -> dict:
    payload = assistant.runtime_status()
    return {
        "status": "ok" if payload["index"].get("ready") else "degraded",
        **payload,
    }


@app.post("/v1/sessions", response_model=CreateSessionResponse)
def create_session(payload: CreateSessionRequest) -> CreateSessionResponse:
    try:
        session = assistant.create_session(
            initial_message=payload.initial_message,
            user_id=payload.user_id,
            variant=payload.variant or "optimized",
        )
        return CreateSessionResponse(session_id=session.session_id, status=session.status, state=session.state, user_id=session.user_id)
    except StrictModeUnavailableError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc
    except ConfigurationError as exc:
        raise HTTPException(status_code=500, detail=str(exc)) from exc


@app.get("/v1/sessions", response_model=list[SessionRecord])
def list_sessions(limit: int = 20) -> list[SessionRecord]:
    try:
        return assistant.list_sessions(limit=max(1, min(limit, 100)))
    except ConfigurationError as exc:
        raise HTTPException(status_code=500, detail=str(exc)) from exc


@app.post("/v1/sessions/{session_id}/messages", response_model=TurnRecord)
def post_message(session_id: str, payload: MessageRequest) -> TurnRecord:
    try:
        return assistant.handle_message(session_id, payload.message, variant=payload.variant or "optimized")
    except SessionNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except StrictModeUnavailableError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc
    except ConfigurationError as exc:
        raise HTTPException(status_code=500, detail=str(exc)) from exc


@app.patch("/v1/sessions/{session_id}/context", response_model=SessionRecord)
def patch_session_context(session_id: str, payload: SessionContextPatchRequest) -> SessionRecord:
    try:
        return assistant.patch_session_context(session_id, payload)
    except SessionNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except ConfigurationError as exc:
        raise HTTPException(status_code=500, detail=str(exc)) from exc


@app.post("/v1/tools/retrieve")
def retrieve(payload: RetrieveRequest) -> dict:
    try:
        return retrieve_tool(
            payload.question,
            top_k=payload.top_k,
            rerank_k=payload.rerank_k,
            user_id=payload.user_id,
            variant=payload.variant or "optimized",
            assistant=assistant,
        )
    except StrictModeUnavailableError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc
    except ConfigurationError as exc:
        raise HTTPException(status_code=500, detail=str(exc)) from exc


@app.get("/v1/catalog/labs", response_model=CatalogLabsResponse)
def get_catalog_labs() -> CatalogLabsResponse:
    try:
        return assistant.get_catalog_labs()
    except ConfigurationError as exc:
        raise HTTPException(status_code=500, detail=str(exc)) from exc


@app.get("/v1/sessions/{session_id}", response_model=SessionRecord)
def get_session(session_id: str) -> SessionRecord:
    try:
        return assistant.get_session(session_id)
    except SessionNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except ConfigurationError as exc:
        raise HTTPException(status_code=500, detail=str(exc)) from exc


@app.get("/v1/sessions/{session_id}/turns", response_model=list[TurnRecord])
def list_turns(session_id: str) -> list[TurnRecord]:
    try:
        return assistant.list_turns(session_id)
    except SessionNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except ConfigurationError as exc:
        raise HTTPException(status_code=500, detail=str(exc)) from exc


@app.get("/v1/sessions/{session_id}/trace/{turn_id}", response_model=TraceResponse)
def get_trace(session_id: str, turn_id: str) -> TraceResponse:
    try:
        return assistant.get_trace(session_id, turn_id)
    except SessionNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except ConfigurationError as exc:
        raise HTTPException(status_code=500, detail=str(exc)) from exc


@app.get("/v1/users/{user_id}/memory")
def get_user_memory(user_id: str) -> list[dict]:
    try:
        return [item.model_dump() for item in assistant.list_user_memories(user_id)]
    except ConfigurationError as exc:
        raise HTTPException(status_code=500, detail=str(exc)) from exc


@app.get("/v1/users/{user_id}/profile", response_model=UserLearningProfile)
def get_user_profile(user_id: str) -> UserLearningProfile:
    try:
        return assistant.get_user_learning_profile(user_id)
    except ConfigurationError as exc:
        raise HTTPException(status_code=500, detail=str(exc)) from exc


@app.get("/v1/instructors/analytics", response_model=InstructorAnalyticsResponse)
def get_instructor_analytics() -> InstructorAnalyticsResponse:
    try:
        return assistant.get_instructor_analytics()
    except ConfigurationError as exc:
        raise HTTPException(status_code=500, detail=str(exc)) from exc


@app.get("/v1/instructors/config", response_model=TeacherConfigPayload)
def get_instructor_config() -> TeacherConfigPayload:
    try:
        return assistant.get_teacher_config()
    except ConfigurationError as exc:
        raise HTTPException(status_code=500, detail=str(exc)) from exc


@app.patch("/v1/instructors/config", response_model=TeacherConfigPayload)
def patch_instructor_config(payload: TeacherConfigPayload) -> TeacherConfigPayload:
    try:
        return assistant.update_teacher_config(payload)
    except ConfigurationError as exc:
        raise HTTPException(status_code=500, detail=str(exc)) from exc
