import logging
from sqlalchemy import create_engine, text
from sqlalchemy.orm import sessionmaker, declarative_base
from .config import settings, ROOT_DIR

logger = logging.getLogger("trustcloud.db")


def _build_engine():
    db_url = settings.DATABASE_URL
    if db_url.startswith("sqlite"):
        return create_engine(db_url, connect_args={"check_same_thread": False})

    try:
        pg_engine = create_engine(
            db_url,
            connect_args={"connect_timeout": 1},
            pool_pre_ping=True,
        )
        with pg_engine.connect() as conn:
            conn.execute(text("SELECT 1"))
        logger.info("Connected to PostgreSQL database: %s", db_url)
        return pg_engine
    except Exception as exc:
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
