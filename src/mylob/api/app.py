from __future__ import annotations

import logging
import time
import uuid
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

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
        container.start()           # event-bus worker + trending refresh + seen purge
        yield
        container.stop()

    app = FastAPI(title="MYLOB Personalized Feed", version="0.1.0", lifespan=lifespan)
    app.state.container = container
    app.add_middleware(CORSMiddleware, allow_origins=list(settings.cors_origins),
                       allow_methods=["*"], allow_headers=["*"])

    @app.middleware("http")
    async def request_context(request: Request, call_next):          # NFR-11
        request.state.request_id = request.headers.get("X-Request-ID") or uuid.uuid4().hex[:12]
        start = time.perf_counter()
        response = await call_next(request)
        response.headers["X-Request-ID"] = request.state.request_id
        logger.info("request_id=%s %s %s -> %d in %.1f ms", request.state.request_id,
                    request.method, request.url.path, response.status_code,
                    (time.perf_counter() - start) * 1000)
        return response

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
