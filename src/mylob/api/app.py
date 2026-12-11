from __future__ import annotations

import logging
import time
import uuid
from contextlib import asynccontextmanager

import anyio
from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from starlette.datastructures import Headers, MutableHeaders
from starlette.types import ASGIApp, Message, Receive, Scope, Send

from mylob.application.errors import Conflict, NotFound, Unauthorized, ValidationFailed
from .container import Container, build_container
from .routers import auth, feed, interactions, posts, topics, users
from .settings import Settings

logger = logging.getLogger("mylob.api")


def create_app(container: Container | None = None, settings: Settings | None = None) -> FastAPI:
    settings = settings or (container.settings if container else Settings.from_env())
    container = container or build_container(settings)

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        anyio.to_thread.current_default_thread_limiter().total_tokens = 100
        container.start()           # event-bus worker + trending refresh + seen purge
        yield
        container.stop()

    app = FastAPI(title="MYLOB Personalized Feed", version="0.1.0", lifespan=lifespan)
    app.state.container = container
    app.add_middleware(CORSMiddleware, allow_origins=list(settings.cors_origins),
                       allow_methods=["*"], allow_headers=["*"])

    class RequestContextMiddleware:                                   # NFR-11 (zero BaseHTTPMiddleware overhead)
        def __init__(self, inner: ASGIApp) -> None:
            self._app = inner

        async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
            if scope["type"] != "http":
                await self._app(scope, receive, send)
                return
            headers = Headers(scope=scope)
            req_id = headers.get("X-Request-ID") or uuid.uuid4().hex[:12]
            scope.setdefault("state", {})["request_id"] = req_id
            start = time.perf_counter()
            status_code = 500

            async def send_wrapper(message: Message) -> None:
                nonlocal status_code
                if message["type"] == "http.response.start":
                    status_code = message["status"]
                    out_headers = MutableHeaders(scope=message)
                    out_headers["X-Request-ID"] = req_id
                await send(message)

            await self._app(scope, receive, send_wrapper)
            logger.info("request_id=%s %s %s -> %d in %.1f ms", req_id,
                        scope.get("method", "-"), scope.get("path", "-"), status_code,
                        (time.perf_counter() - start) * 1000)

    app.add_middleware(RequestContextMiddleware)

    def _error(status: int):
        async def handler(_: Request, exc: Exception):
            return JSONResponse(status_code=status, content={"detail": str(exc)})
        return handler

    app.add_exception_handler(ValidationFailed, _error(422))
    app.add_exception_handler(NotFound, _error(404))
    app.add_exception_handler(Conflict, _error(409))
    app.add_exception_handler(Unauthorized, _error(401))

    @app.get("/health", tags=["meta"])
    def health():
        return {"status": "ok"}

    for module in (auth, topics, users, posts, feed, interactions):
        app.include_router(module.router)
    return app


def app_factory() -> FastAPI:   # uvicorn --factory mylob.api.app:app_factory
    return create_app()
