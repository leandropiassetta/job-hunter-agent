"""SQLAlchemy engine construction without global connection state."""

from sqlalchemy import Engine, create_engine
from sqlalchemy.engine import URL, make_url


def _psycopg_database_url(database_url: str) -> URL:
    """Select psycopg 3 when a provider supplies a driver-neutral PostgreSQL URL."""

    url = make_url(database_url)
    if url.drivername in {"postgres", "postgresql"}:
        return url.set(drivername="postgresql+psycopg")
    return url


def create_database_engine(
    database_url: str,
    *,
    echo: bool = False,
) -> Engine:
    return create_engine(
        _psycopg_database_url(database_url),
        echo=echo,
        pool_pre_ping=True,
    )
