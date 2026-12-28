import logging
from sqlalchemy import create_engine, text
from sqlalchemy.orm import sessionmaker, declarative_base
from .config import settings, ROOT_DIR

logger = logging.getLogger("trustcloud.db")


def _normalize_database_url(url: str) -> str:
    """Normalize managed Postgres URLs (e.g. Neon) to SQLAlchemy's psycopg v3 dialect."""
    if url.startswith("postgres://"):
        return "postgresql+psycopg://" + url[len("postgres://"):]
    if url.startswith("postgresql://"):
        return "postgresql+psycopg://" + url[len("postgresql://"):]
    return url


def _build_engine():
    db_url = _normalize_database_url(settings.DATABASE_URL)

    if not db_url:
        if settings.IS_PRODUCTION:
            raise RuntimeError("DATABASE_URL environment variable is required in production.")
        fallback_path = (ROOT_DIR / "backend" / "trustcloud_prod.db").as_posix()
        return create_engine(f"sqlite:///{fallback_path}", connect_args={"check_same_thread": False})

    if db_url.startswith("sqlite"):
        return create_engine(db_url, connect_args={"check_same_thread": False})

    try:
        pg_engine = create_engine(
            db_url,
            connect_args={"connect_timeout": 10},
            pool_pre_ping=True,
            pool_recycle=300,
        )
        with pg_engine.connect() as conn:
            conn.execute(text("SELECT 1"))
        logger.info("Connected to PostgreSQL database successfully.")
        return pg_engine
    except Exception as exc:
        if settings.IS_PRODUCTION:
            logger.error("Failed to connect to PostgreSQL database in production: %s", exc)
            raise
        fallback_path = (ROOT_DIR / "backend" / "trustcloud_prod.db").as_posix()
        fallback_url = f"sqlite:///{fallback_path}"
        logger.info("PostgreSQL unavailable; using local SQLite store: %s", fallback_url)
        return create_engine(fallback_url, connect_args={"check_same_thread": False})


engine = _build_engine()
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
Base = declarative_base()


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
