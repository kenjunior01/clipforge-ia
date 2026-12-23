# ClipForge IA — Conexão com banco de dados
from sqlalchemy import create_engine, inspect, text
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


def _apply_additive_migrations() -> None:
    """Adiciona colunas/índices novos em tabelas já existentes (create_all não altera)."""
    inspector = inspect(engine)
    tables = set(inspector.get_table_names())
    with engine.begin() as conn:
        if "payments" in tables:
            existing = {column["name"] for column in inspector.get_columns("payments")}
            additions = {
                "provider": "VARCHAR(20) NOT NULL DEFAULT 'paysuite'",
                "amount_charged": "FLOAT",
                "provider_payment_id": "VARCHAR(64)",
            }
            for column, ddl in additions.items():
                if column not in existing:
                    conn.execute(
                        text(f"ALTER TABLE payments ADD COLUMN {column} {ddl}")
                    )
            conn.execute(
                text(
                    "CREATE UNIQUE INDEX IF NOT EXISTS ix_payments_provider_payment_id "
                    "ON payments (provider_payment_id)"
                )
            )
        if "video_tasks" in tables:
            existing_tasks = {
                column["name"] for column in inspector.get_columns("video_tasks")
            }
            if "materials_json" not in existing_tasks:
                conn.execute(
                    text("ALTER TABLE video_tasks ADD COLUMN materials_json TEXT")
                )


def init_db() -> None:
    """Cria as tabelas na primeira utilização (idempotente)."""
    global _schema_initialized
    if _schema_initialized:
        return
    import models  # noqa: F401  — registra os modelos no metadata antes do create_all

    Base.metadata.create_all(bind=engine)
    _apply_additive_migrations()
    _schema_initialized = True


def get_db():
    init_db()
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
