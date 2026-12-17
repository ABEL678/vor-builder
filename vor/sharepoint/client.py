"""Клиент SharePoint (Витрокад) через REST API.

Собственная реализация на httpx, без внешних библиотек SharePoint.
"""

from __future__ import annotations

from urllib.parse import urljoin

import httpx
from loguru import logger

from vor.exceptions import SharePointError
from vor.sharepoint.models import SharePointFile


class SharePointClient:
    """Свой клиент SharePoint (через REST API)."""

    def __init__(
        self,
        site_url: str,
        username: str,
        password: str,
        *,
        timeout: float = 30.0,
        client: httpx.Client | None = None,
    ) -> None:
        """Создать клиент.

        Args:
            site_url: URL сайта SharePoint.
            username: Логин.
            password: Пароль.
            timeout: Таймаут HTTP-запросов, сек.
            client: Готовый httpx.Client (для тестов / инъекции).

        Raises:
            SharePointError: Если не задан URL сайта.
        """
        self._site_url = site_url.rstrip("/")
        if not self._site_url:
            raise SharePointError("Не задан URL сайта SharePoint")
        self._auth = (username, password)
        self._client = client or httpx.Client(auth=self._auth, timeout=timeout)

    def __enter__(self) -> SharePointClient:
        return self

    def __exit__(self, exc_type, exc_val, exc_tb) -> None:
        self.close()

    def close(self) -> None:
        """Закрыть HTTP-клиент."""
        self._client.close()

    def list_files(self, folder: str) -> list[SharePointFile]:
        """Список файлов в папке.

        Args:
            folder: Серверный путь к папке на сайте SharePoint.

        Returns:
            Список SharePointFile.

        Raises:
            SharePointError: Ошибка HTTP или неожиданный формат ответа.
        """
        url = (
            f"{self._site_url}/_api/web/GetFolderByServerRelativeUrl"
            f"('{folder}')/Files"
        )
        try:
            response = self._client.get(url, headers={"Accept": "application/json"})
            response.raise_for_status()
        except httpx.HTTPError as exc:
            raise SharePointError(
                f"Не удалось получить список файлов SharePoint: {exc}"
            ) from exc

        try:
            results = response.json()["d"]["results"]
        except (KeyError, TypeError, ValueError) as exc:
            raise SharePointError("Неожиданный ответ SharePoint API") from exc

        files = [SharePointFile(**item) for item in results]
        logger.info("SharePoint: файлов в папке '{}': {}", folder, len(files))
        return files

    def download_file(self, file_url: str) -> bytes:
        """Скачать файл.

        Args:
            file_url: Полный URL или серверный путь файла
                (например, ``ServerRelativeUrl``).

        Returns:
            Содержимое файла в байтах.

        Raises:
            SharePointError: Ошибка HTTP.
        """
        url = self._resolve_url(file_url)
        try:
            response = self._client.get(url)
            response.raise_for_status()
        except httpx.HTTPError as exc:
            raise SharePointError(f"Не удалось скачать файл: {exc}") from exc
        return response.content

    def upload_file(self, folder: str, filename: str, content: bytes) -> None:
        """Загрузить файл в папку SharePoint.

        Args:
            folder: Серверный путь к папке.
            filename: Имя файла.
            content: Содержимое файла.

        Raises:
            SharePointError: Ошибка HTTP.
        """
        url = (
            f"{self._site_url}/_api/web/GetFolderByServerRelativeUrl"
            f"('{folder}')/Files/add(url='{filename}',overwrite=true)"
        )
        try:
            response = self._client.post(url, content=content)
            response.raise_for_status()
        except httpx.HTTPError as exc:
            raise SharePointError(
                f"Не удалось загрузить файл в SharePoint: {exc}"
            ) from exc
        logger.info("SharePoint: файл загружен: {}", filename)

    def _resolve_url(self, file_url: str) -> str:
        """Преобразовать серверный путь в полный URL (или вернуть как есть)."""
        if file_url.startswith(("http://", "https://")):
            return file_url
        return urljoin(f"{self._site_url}/", file_url)
