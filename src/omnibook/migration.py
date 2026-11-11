"""Versioned database migrations through Alembic and SQLAlchemy."""

from pathlib import Path

from alembic import command
from alembic.config import Config
from sqlalchemy.engine import Engine


def migration_config() -> Config:
    config = Config()
    config.set_main_option("script_location", str(Path(__file__).parent / "db" / "migrations"))
    return config


def upgrade(engine: Engine, revision: str = "head") -> None:
    """Apply pending revisions atomically using a dedicated migration engine."""
    config = migration_config()
    with engine.begin() as connection:
        config.attributes["connection"] = connection
        command.upgrade(config, revision)
