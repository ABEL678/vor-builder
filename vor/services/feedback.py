"""Сервис замечаний к ВОР."""

from __future__ import annotations

from typing import Any

from vor.db import Database


def list_vor_documents() -> list[dict[str, Any]]:
    """Список ВОР для селектора замечаний."""
    with Database() as db:
        return db.list_vor_documents()


def list_feedback(vor_id: int | None = None) -> list[dict[str, Any]]:
    """Список замечаний (опционально — по ВОР)."""
    with Database() as db:
        return db.list_feedback(vor_id=vor_id)


def save_feedback(
    vor_id: int,
    issue_text: str,
    severity: str,
    affected_rows: list[int] | None,
) -> int:
    """Сохранить новое замечание."""
    with Database() as db:
        return db.save_feedback(vor_id, issue_text, severity, affected_rows)


def mark_fixed(feedback_id: int) -> None:
    """Отметить замечание исправленным."""
    with Database() as db:
        db.mark_feedback_fixed(feedback_id)


def delete_feedback(feedback_id: int) -> None:
    """Удалить замечание."""
    with Database() as db:
        db.delete_feedback(feedback_id)
