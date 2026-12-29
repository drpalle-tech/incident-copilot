"""HTTP API. Responses are Server-Sent Events so the UI shows graph steps and tokens live."""

import json
import logging
import secrets
from collections.abc import Iterator
from contextlib import asynccontextmanager

from fastapi import Depends, FastAPI, Header, HTTPException, Request
from fastapi.responses import StreamingResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from copilot import telemetry
from copilot.config import Settings, get_settings
from copilot.service import Conflict, CopilotService, create_service

log = logging.getLogger("copilot.api")
THREAD_ID = r"^[A-Za-z0-9-]{8,64}$"


class ChatRequest(BaseModel):
    thread_id: str = Field(pattern=THREAD_ID)
    message: str = Field(min_length=1, max_length=2000)


class ApprovalRequest(BaseModel):
    thread_id: str = Field(pattern=THREAD_ID)
    approved: bool


def sse(events: Iterator[dict]) -> Iterator[str]:
    try:
        for event in events:
            yield f"data: {json.dumps(event)}\n\n"
    except Exception:
        log.exception("run failed")  # details go to logs, never to the client
        error = {"type": "error", "message": "The request failed. Check the server logs."}
        yield f"data: {json.dumps(error)}\n\n"


def create_app(settings: Settings | None = None, service: CopilotService | None = None) -> FastAPI:
    settings = settings or get_settings()
    if settings.profile == "azure" and not settings.api_key:
        raise RuntimeError("API_KEY is required in the azure profile")

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        telemetry.setup(settings)
        app.state.service = service or create_service(settings)
        yield

    app = FastAPI(title="Incident Copilot", lifespan=lifespan)

    def authorize(x_api_key: str = Header(default="")) -> None:
        if settings.api_key and not secrets.compare_digest(
            x_api_key.encode(), settings.api_key.encode()
        ):
            raise HTTPException(401, "Invalid API key")

    def stream(start) -> StreamingResponse:
        try:
            events = start()
        except Conflict as error:
            raise HTTPException(409, str(error)) from error
        return StreamingResponse(sse(events), media_type="text/event-stream")

    @app.get("/healthz")
    def health() -> dict:
        return {"status": "ok", "profile": settings.profile}

    @app.post("/api/chat", dependencies=[Depends(authorize)])
    def chat(body: ChatRequest, request: Request):
        return stream(lambda: request.app.state.service.ask(body.thread_id, body.message))

    @app.post("/api/approve", dependencies=[Depends(authorize)])
    def approve(body: ApprovalRequest, request: Request):
        return stream(lambda: request.app.state.service.resume(body.thread_id, body.approved))

    if settings.web_dir.is_dir():
        app.mount("/", StaticFiles(directory=settings.web_dir, html=True), name="web")
    return app
