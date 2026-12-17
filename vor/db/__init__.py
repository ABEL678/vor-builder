"""Работа с базой данных SQLite.

Используется стандартный sqlite3 (stdlib), без ORM.

Схема БД — в docs/context/DATABASE.md.

Пример:

    from vor.db import Database

    with Database() as db:
        spec_id = db.save_specification(
            spec_code="АТ-РД-ВК-С-00",
            revision="РЕВ. 03",
            revision_date=date(2026, 10, 15),
            discipline="ВК",
            source_file="data/input/СО_ВК.xlsx",
            source_hash="abc123",
            parsed_data={"sections": []},
        )
        print(spec_id)
"""

from vor.db.cache import CacheMixin
from vor.db.core import _DatabaseCore
from vor.db.feedback import FeedbackMixin
from vor.db.schema import DDL
from vor.db.specs import SpecsMixin
from vor.db.vors import VorsMixin


class Database(
    SpecsMixin,
    VorsMixin,
    FeedbackMixin,
    CacheMixin,
    _DatabaseCore,
):
    """Обёртка над SQLite.

    Используется как контекстный менеджер:

        with Database() as db:
            db.save_specification(...)

    Или напрямую:

        db = Database()
        try:
            ...
        finally:
            db.close()
    """


__all__ = ["Database", "DDL"]
