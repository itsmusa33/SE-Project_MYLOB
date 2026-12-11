from __future__ import annotations

from sqlalchemy import Engine, create_engine


def create_db_engine(url: str, pool_size: int = 30, max_overflow: int = 30) -> Engine:
    """`url` like postgresql+psycopg://user:pass@host:5432/mylob.

    Repositories use short-lived `engine.begin()` transactions (or autocommit
    for single-statement reads), so one Engine is safely shared by request
    threads, the event-bus worker and scheduled jobs.
    """
    return create_engine(
        url, pool_size=pool_size, max_overflow=max_overflow, pool_recycle=1800
    )


def read_only_engine(engine: Engine) -> Engine:
    """Autocommit execution view for single-statement SELECTs (skips BEGIN/COMMIT)."""
    return engine.execution_options(isolation_level="AUTOCOMMIT")


def create_telemetry_engine(url: str) -> Engine:
    """Small autocommit pool with synchronous_commit=off for async EventBus writes."""
    return create_engine(
        url,
        pool_size=4,
        max_overflow=4,
        pool_recycle=1800,
        isolation_level="AUTOCOMMIT",
        connect_args={"options": "-c synchronous_commit=off"},
    )
