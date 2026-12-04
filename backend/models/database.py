import os
from collections.abc import Generator
from contextlib import contextmanager

from sqlalchemy import create_engine
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker


class Base(DeclarativeBase):
    pass


DATABASE_URL = os.getenv("DATABASE_URL", "sqlite:////tmp/droplet.db")
engine = create_engine(
    DATABASE_URL,
    pool_pre_ping=True,
    **({
        "pool_size": int(os.getenv("DATABASE_POOL_SIZE", "2")),
        "max_overflow": int(os.getenv("DATABASE_MAX_OVERFLOW", "1")),
        "pool_timeout": 15,
    } if DATABASE_URL.startswith("postgresql") else {}),
    connect_args={"options": "-c timezone=UTC"} if DATABASE_URL.startswith("postgresql") else {},
)
SessionLocal = sessionmaker(autoflush=False, bind=engine)


@contextmanager
def session_scope() -> Generator[Session, None, None]:
    session = SessionLocal()

    try:
        yield session
        session.commit()
    except Exception:
        session.rollback()
        raise
    finally:
        session.close()
