# ClipForge IA — Conexão com banco de dados
from sqlalchemy import create_engine
from sqlalchemy.orm import declarative_base, sessionmaker

from config import settings

DATABASE_URL = settings.database_url
_IS_SQLITE = DATABASE_URL.startswith("sqlite")

if _IS_SQLITE:
    engine = create_engine(DATABASE_URL, connect_args={"check_same_thread": False})
else:
    engine = create_engine(
        DATABASE_URL,
        pool_pre_ping=True,
        pool_recycle=280,
        pool_size=3,
        max_overflow=5,
        connect_args={"connect_timeout": 10},
    )

SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
Base = declarative_base()

_schema_initialized = False


def init_db() -> None:
    """Cria as tabelas na primeira utilização (idempotente)."""
    global _schema_initialized
    if _schema_initialized:
        return
    import models  # noqa: F401  — registra os modelos no metadata antes do create_all

    Base.metadata.create_all(bind=engine)
    _schema_initialized = True


def get_db():
    init_db()
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
