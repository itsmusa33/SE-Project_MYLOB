from __future__ import annotations

from sqlalchemy import Engine, create_engine


def create_db_engine(url: str, pool_size: int = 10, max_overflow: int = 10) -> Engine:
    """`url` like postgresql+psycopg://user:pass@host:5432/mylob.

    Repositories use short-lived `engine.begin()` transactions, so one Engine is
    safely shared by request threads, the event-bus worker and scheduled jobs.
    """
    return create_engine(url, pool_size=pool_size, max_overflow=max_overflow, pool_pre_ping=True)
