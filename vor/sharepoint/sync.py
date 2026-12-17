"""Синхронизация спецификаций из SharePoint (Витрокад) в БД."""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path

from loguru import logger

from vor.config import PROJECT_ROOT
from vor.services import specs as specs_service
from vor.sharepoint.client import SharePointClient

DEFAULT_DOWNLOAD_DIR = PROJECT_ROOT / "data" / "input"


@dataclass
class SyncResult:
    """Результат синхронизации СО из SharePoint."""

    downloaded: list[str] = field(default_factory=list)
    spec_ids: list[int] = field(default_factory=list)
    skipped: list[str] = field(default_factory=list)
    errors: dict[str, str] = field(default_factory=dict)


def sync_specifications(
    client: SharePointClient,
    folder: str,
    *,
    discipline: str = "ВК",
    db_path: str | Path | None = None,
    download_dir: Path | None = None,
) -> SyncResult:
    """Синхронизировать СО из Витрокад в vor.db.

    Скачивает все .xlsx-файлы из папки, сохраняет их в ``download_dir``,
    парсит и сохраняет в БД. Не-xlsx файлы пропускаются; ошибки по
    отдельному файлу не прерывают синхронизацию остальных.

    Функция синхронная (httpx.Client и sqlite3 синхронные); асинхронные
    вызывающие стороны (UI) запускают её через ``asyncio.to_thread``.

    Args:
        client: Клиент SharePoint.
        folder: Серверный путь к папке со спецификациями.
        discipline: Код дисциплины для сохраняемых СО.
        db_path: Путь к БД (None — из settings).
        download_dir: Куда сохранять скачанные файлы
            (None — ``data/input``).

    Returns:
        SyncResult со списками скачанных ID, пропусков и ошибок.
    """
    target_dir = (
        Path(download_dir) if download_dir is not None else DEFAULT_DOWNLOAD_DIR
    )
    target_dir.mkdir(parents=True, exist_ok=True)
    result = SyncResult()

    files = client.list_files(folder)
    for file in files:
        if not file.Name.lower().endswith(".xlsx"):
            result.skipped.append(file.Name)
            continue
        try:
            content = client.download_file(file.ServerRelativeUrl)
            dest = target_dir / file.Name
            dest.write_bytes(content)
            imported = specs_service.import_spec_file(
                dest, discipline=discipline, db_path=db_path
            )
        except Exception as exc:
            logger.warning("SharePoint: не удалось обработать '{}': {}", file.Name, exc)
            result.errors[file.Name] = str(exc)
            continue
        result.downloaded.append(file.Name)
        result.spec_ids.append(imported.spec_id)
        logger.info(
            "SharePoint: загружена СО '{}' → spec_id={}",
            file.Name,
            imported.spec_id,
        )
    return result
