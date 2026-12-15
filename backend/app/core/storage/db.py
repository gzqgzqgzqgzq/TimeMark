import os
import logging
from pathlib import Path

from sqlalchemy import create_engine, event, inspect
from sqlalchemy.orm import sessionmaker

from app.core.storage.models import Base
from app.core.config import settings


_ENGINE = None
_SessionLocal = None
logger = logging.getLogger(__name__)

def _assert_core_tables_exist(engine) -> None:
    insp = inspect(engine)
    required_tables = [
        "documents",
        "chunks",
        "vectors",
        "assets",
        "asset_vectors",
        "users",
        "spaces",
        "space_members",
        "user_onboarding",
    ]
    missing = [t for t in required_tables if not insp.has_table(t)]
    if missing:
        raise RuntimeError(f"Database schema initialization incomplete; missing tables: {missing}")

def _enable_sqlite_foreign_keys(engine) -> None:
    """Ensure SQLite actually enforces declared FK constraints on every connection."""
    if engine.dialect.name != "sqlite":
        return

    @event.listens_for(engine, "connect")
    def _set_sqlite_pragma(dbapi_connection, _connection_record) -> None:
        cursor = dbapi_connection.cursor()
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.close()


def init_db(database_url: str, storage_dir: str) -> None:
    global _ENGINE, _SessionLocal
    os.makedirs(storage_dir, exist_ok=True)

    _ENGINE = create_engine(database_url, future=True)
    _enable_sqlite_foreign_keys(_ENGINE)
    _SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=_ENGINE, future=True)

    # ---- Schema management ----
    # English: Alembic is the primary/official schema management path.
    # In review/production, use RUN_MIGRATIONS_ON_STARTUP=1 (preferred),
    # or run `alembic upgrade head` manually before starting the server.
    if settings.run_migrations_on_startup:
        try:
            _run_alembic_upgrade(database_url)
            _assert_core_tables_exist(_ENGINE)
        except Exception as e:
            raise RuntimeError(f"Alembic migration failed: {e}")

    elif settings.db_allow_create_all_fallback:
        # English: Explicit dev-only fallback for a brand-new local DB.
        # Do NOT use this for review/production environments.
        Base.metadata.create_all(bind=_ENGINE)
        logger.warning(
            "DB_ALLOW_CREATE_ALL_FALLBACK=1 enabled: schema was initialized via "
            "SQLAlchemy create_all(). This mode is for local development only."
        )

    else:
        # English: Manual-Alembic mode.
        # Schema should already be initialized by `alembic upgrade head`.
        # We intentionally do not call create_all() here.
        logger.info(
            "RUN_MIGRATIONS_ON_STARTUP=0 and DB_ALLOW_CREATE_ALL_FALLBACK=0; "
            "assuming schema is already initialized via Alembic."
        )


def _find_alembic_ini() -> str:
    here = Path(__file__).resolve()
    for parent in here.parents:
        candidate = parent / "alembic.ini"
        if candidate.exists():
            return str(candidate)
    raise FileNotFoundError("alembic.ini not found in any parent directory")


def _run_alembic_upgrade(database_url: str) -> None:
    """Run `alembic upgrade head` programmatically.

    English: This keeps the deployment steps simple on a weak server.
    """
    from alembic import command
    from alembic.config import Config

    ini_path = _find_alembic_ini()
    cfg = Config(ini_path)

    # English: Ensure Alembic uses the same runtime DB URL as SQLAlchemy engine.
    cfg.set_main_option("sqlalchemy.url", database_url.replace("%", "%%"))

    # English: Do not let Alembic override Uvicorn logging config.
    cfg.attributes["configure_logger"] = False

    command.upgrade(cfg, "head")


def get_session():
    if _SessionLocal is None:
        raise RuntimeError("Database not initialized.")
    return _SessionLocal()