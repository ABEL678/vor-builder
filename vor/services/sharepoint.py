"""Сервис загрузки СО из SharePoint (Витрокад)."""

from __future__ import annotations

from pathlib import Path

from vor.config import settings
from vor.exceptions import SharePointError
from vor.sharepoint.client import SharePointClient
from vor.sharepoint.sync import SyncResult, sync_specifications


def is_configured() -> bool:
    """Заданы ли в настройках URL и учётные данные SharePoint."""
    return bool(
        settings.sharepoint_url
        and settings.sharepoint_username
        and settings.sharepoint_password
    )


def load_from_sharepoint(
    *,
    folder: str | None = None,
    discipline: str = "ВК",
    db_path: str | Path | None = None,
    download_dir: Path | None = None,
) -> SyncResult:
    """Загрузить СО из Витрокад (SharePoint) в БД.

    Args:
        folder: Папка на сайте (None — из ``settings.sharepoint_specs_folder``).
        discipline: Код дисциплины.
        db_path: Путь к БД (None — из settings).
        download_dir: Куда сохранять файлы (None — ``data/input``).

    Returns:
        SyncResult.

    Raises:
        SharePointError: Если SharePoint не настроен или ошибка клиента.
    """
    if not is_configured():
        raise SharePointError(
            "SharePoint не настроен: заполните SHAREPOINT_URL, "
            "SHAREPOINT_USERNAME, SHAREPOINT_PASSWORD в .env"
        )
    target_folder = folder or settings.sharepoint_specs_folder
    with SharePointClient(
        settings.sharepoint_url,
        settings.sharepoint_username,
        settings.sharepoint_password,
    ) as client:
        return sync_specifications(
            client,
            target_folder,
            discipline=discipline,
            db_path=db_path,
            download_dir=download_dir,
        )
