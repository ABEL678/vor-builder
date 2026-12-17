"""Тесты синхронизации SharePoint и сервиса загрузки СО."""

from __future__ import annotations

from pathlib import Path
from types import SimpleNamespace
from unittest.mock import MagicMock

import pytest

from vor.exceptions import SharePointError, SpecParseError
from vor.services import sharepoint as sharepoint_service
from vor.sharepoint import sync as sync_module
from vor.sharepoint.models import SharePointFile
from vor.sharepoint.sync import SyncResult, sync_specifications


class _FakeClient:
    """Заглушка SharePointClient для sync-тестов."""

    def __init__(
        self, files: list[SharePointFile], contents: dict[str, bytes | Exception]
    ):
        self._files = files
        self._contents = contents
        self.folder: str | None = None

    def list_files(self, folder: str) -> list[SharePointFile]:
        self.folder = folder
        return self._files

    def download_file(self, url: str) -> bytes:
        value = self._contents[url]
        if isinstance(value, Exception):
            raise value
        return value


def _sp_file(name: str) -> SharePointFile:
    return SharePointFile(
        Name=name,
        ServerRelativeUrl=f"/sites/vitro/{name}",
        Length=10,
        TimeLastModified="2026-10-27T10:00:00Z",
    )


def test_sync_downloads_saves_and_skips(monkeypatch, tmp_path: Path) -> None:
    """Скачивает .xlsx, сохраняет в БД, пропускает прочие, ловит ошибки."""
    files = [_sp_file("СО-1.xlsx"), _sp_file("readme.txt"), _sp_file("bad.xlsx")]
    client = _FakeClient(
        files,
        {
            "/sites/vitro/СО-1.xlsx": b"good",
            "/sites/vitro/bad.xlsx": b"bad",
        },
    )

    def fake_import(path, *, discipline="ВК", db_path=None):
        assert Path(path).name in {"СО-1.xlsx", "bad.xlsx"}
        assert discipline == "ВК"
        assert db_path == "db.sqlite"
        if Path(path).name == "bad.xlsx":
            raise SpecParseError("boom")
        return SimpleNamespace(spec_id=7, items_count=2)

    monkeypatch.setattr(sync_module.specs_service, "import_spec_file", fake_import)

    result = sync_specifications(
        client,
        "/sites/vitro/specs",
        discipline="ВК",
        db_path="db.sqlite",
        download_dir=tmp_path,
    )

    assert client.folder == "/sites/vitro/specs"
    assert result.downloaded == ["СО-1.xlsx"]
    assert result.spec_ids == [7]
    assert result.skipped == ["readme.txt"]
    assert "boom" in result.errors["bad.xlsx"]
    assert (tmp_path / "СО-1.xlsx").read_bytes() == b"good"
    assert (tmp_path / "bad.xlsx").read_bytes() == b"bad"


def test_sync_captures_download_error(monkeypatch, tmp_path: Path) -> None:
    """Ошибка скачивания не прерывает синхронизацию, попадает в errors."""
    files = [_sp_file("a.xlsx")]
    client = _FakeClient(files, {"/sites/vitro/a.xlsx": SharePointError("нет связи")})
    monkeypatch.setattr(sync_module.specs_service, "import_spec_file", MagicMock())

    result = sync_specifications(client, "/f", download_dir=tmp_path)

    assert result.downloaded == []
    assert result.spec_ids == []
    assert result.errors == {"a.xlsx": "нет связи"}


def test_sync_result_defaults() -> None:
    """SyncResult по умолчанию пуст."""
    result = SyncResult()
    assert result.downloaded == []
    assert result.spec_ids == []
    assert result.skipped == []
    assert result.errors == {}


def test_load_from_sharepoint_not_configured(monkeypatch) -> None:
    """Пустые настройки SharePoint → SharePointError."""
    monkeypatch.setattr(
        sharepoint_service,
        "settings",
        SimpleNamespace(
            sharepoint_url="",
            sharepoint_username="",
            sharepoint_password="",
            sharepoint_specs_folder="/specs",
        ),
    )
    with pytest.raises(SharePointError):
        sharepoint_service.load_from_sharepoint()


def test_is_configured(monkeypatch) -> None:
    """is_configured проверяет URL и учётные данные."""
    cfg = SimpleNamespace(
        sharepoint_url="https://vitro.example.com",
        sharepoint_username="u",
        sharepoint_password="p",
        sharepoint_specs_folder="/specs",
    )
    monkeypatch.setattr(sharepoint_service, "settings", cfg)
    assert sharepoint_service.is_configured() is True

    cfg.sharepoint_password = ""
    assert sharepoint_service.is_configured() is False


def test_load_from_sharepoint_success(monkeypatch) -> None:
    """Загрузка: клиент из settings, sync с папкой по умолчанию."""
    cfg = SimpleNamespace(
        sharepoint_url="https://vitro.example.com",
        sharepoint_username="u",
        sharepoint_password="p",
        sharepoint_specs_folder="/specs",
    )
    monkeypatch.setattr(sharepoint_service, "settings", cfg)

    fake_client = MagicMock()
    fake_client.__enter__.return_value = fake_client
    fake_client.__exit__.return_value = False
    client_mock = MagicMock(return_value=fake_client)
    monkeypatch.setattr(sharepoint_service, "SharePointClient", client_mock)

    expected = SyncResult(downloaded=["a.xlsx"], spec_ids=[1])
    sync_mock = MagicMock(return_value=expected)
    monkeypatch.setattr(sharepoint_service, "sync_specifications", sync_mock)

    result = sharepoint_service.load_from_sharepoint(discipline="ОВ1")

    assert result is expected
    client_mock.assert_called_once_with("https://vitro.example.com", "u", "p")
    sync_mock.assert_called_once_with(
        fake_client,
        "/specs",
        discipline="ОВ1",
        db_path=None,
        download_dir=None,
    )
    fake_client.__exit__.assert_called_once()


def test_load_from_sharepoint_custom_folder_and_paths(monkeypatch, tmp_path) -> None:
    """Явные folder/db_path/download_dir передаются в sync."""
    cfg = SimpleNamespace(
        sharepoint_url="https://vitro.example.com",
        sharepoint_username="u",
        sharepoint_password="p",
        sharepoint_specs_folder="/default",
    )
    monkeypatch.setattr(sharepoint_service, "settings", cfg)
    fake_client = MagicMock()
    fake_client.__enter__.return_value = fake_client
    fake_client.__exit__.return_value = False
    monkeypatch.setattr(
        sharepoint_service, "SharePointClient", MagicMock(return_value=fake_client)
    )
    sync_mock = MagicMock(return_value=SyncResult())
    monkeypatch.setattr(sharepoint_service, "sync_specifications", sync_mock)

    sharepoint_service.load_from_sharepoint(
        folder="/custom",
        discipline="ВК",
        db_path="db.sqlite",
        download_dir=tmp_path,
    )

    sync_mock.assert_called_once_with(
        fake_client,
        "/custom",
        discipline="ВК",
        db_path="db.sqlite",
        download_dir=tmp_path,
    )
