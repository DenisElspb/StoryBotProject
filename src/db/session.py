"""Создание движка БД и фабрики сессий."""

from __future__ import annotations

from typing import Dict, Any

from sqlalchemy import create_engine
from sqlalchemy.engine import Engine
from sqlalchemy.orm import sessionmaker, Session

from src.config import Config


def get_engine_from_config(config: Config) -> Engine:
    """Создать SQLAlchemy engine из конфигурации."""
    connect_args: Dict[str, Any] = {}
    if config.database_url.startswith("sqlite"):
        connect_args = {"check_same_thread": False}
    return create_engine(
        config.database_url, echo=False, future=True, connect_args=connect_args
    )


def get_session_factory(config: Config) -> sessionmaker[Session]:
    """Создать фабрику сессий."""
    engine = get_engine_from_config(config)
    return sessionmaker(
        bind=engine, autoflush=False, autocommit=False, expire_on_commit=False
    )
