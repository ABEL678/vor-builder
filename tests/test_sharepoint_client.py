"""Тесты клиента SharePoint и моделей (vor/sharepoint)."""

from __future__ import annotations

import httpx
import pytest

from vor.exceptions import SharePointError
from vor.sharepoint.client import SharePointClient
from vor.sharepoint.models import SharePointFile


def _client_with(handler) -> SharePointClient:
    """Создать клиент с MockTransport (без реальной сети)."""
    transport = httpx.MockTransport(handler)
    http_client = httpx.Client(transport=transport, auth=("user", "pass"))
    return SharePointClient(
        "https://vitro.example.com",
        "user",
        "pass",
        client=http_client,
    )


def test_list_files_parses_response() -> None:
    """list_files → GET к REST API, парсинг в SharePointFile."""

    def handler(request: httpx.Request) -> httpx.Response:
        assert request.method == "GET"
        assert "GetFolderByServerRelativeUrl" in str(request.url)
        assert str(request.url).endswith("/Files")
        assert request.headers["accept"] == "application/json"
        return httpx.Response(
            200,
            json={
                "d": {
                    "results": [
                        {
                            "Name": "СО-1.xlsx",
                            "ServerRelativeUrl": "/sites/vitro/СО-1.xlsx",
                            "Length": 123,
                            "TimeLastModified": "2026-10-27T10:00:00Z",
                            "ExtraField": "ignored",
                        },
                        {
                            "Name": "ПО.xlsx",
                            "ServerRelativeUrl": "/sites/vitro/ПО.xlsx",
                            "Length": 5,
                            "TimeLastModified": "2026-10-27T10:00:00Z",
                        },
                    ]
                }
            },
        )

    client = _client_with(handler)
    try:
        files = client.list_files("/sites/vitro/specs")
    finally:
        client.close()

    assert len(files) == 2
    assert isinstance(files[0], SharePointFile)
    assert files[0].Name == "СО-1.xlsx"
    assert files[0].Length == 123
    assert files[1].Name == "ПО.xlsx"


def test_list_files_http_error() -> None:
    """HTTP-ошибка → SharePointError."""
    client = _client_with(lambda request: httpx.Response(500, text="error"))
    try:
        with pytest.raises(SharePointError):
            client.list_files("/specs")
    finally:
        client.close()


def test_list_files_bad_json() -> None:
    """Неожиданный ответ API → SharePointError."""
    client = _client_with(lambda request: httpx.Response(200, text="not json"))
    try:
        with pytest.raises(SharePointError):
            client.list_files("/specs")
    finally:
        client.close()


def test_download_file_absolute_and_server_relative() -> None:
    """download_file: полный URL и серверный путь."""
    seen: list[str] = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(str(request.url))
        return httpx.Response(200, content=b"xlsx-bytes")

    client = _client_with(handler)
    try:
        assert client.download_file("https://cdn.example.com/a.xlsx") == b"xlsx-bytes"
        assert client.download_file("/sites/vitro/a.xlsx") == b"xlsx-bytes"
    finally:
        client.close()

    assert seen == [
        "https://cdn.example.com/a.xlsx",
        "https://vitro.example.com/sites/vitro/a.xlsx",
    ]


def test_download_file_http_error() -> None:
    """Ошибка скачивания → SharePointError."""
    client = _client_with(lambda request: httpx.Response(404))
    try:
        with pytest.raises(SharePointError):
            client.download_file("/sites/vitro/missing.xlsx")
    finally:
        client.close()


def test_upload_file_posts_content() -> None:
    """upload_file → POST в Files/add с содержимым."""
    captured: dict[str, object] = {}

    def handler(request: httpx.Request) -> httpx.Response:
        captured["method"] = request.method
        captured["url"] = str(request.url)
        captured["content"] = request.content
        return httpx.Response(200, json={"d": {}})

    client = _client_with(handler)
    try:
        client.upload_file("/sites/vitro/specs", "ВОР.xlsx", b"data")
    finally:
        client.close()

    assert captured["method"] == "POST"
    url = str(captured["url"])
    assert "Files/add" in url
    assert "overwrite=true" in url
    assert captured["content"] == b"data"


def test_upload_file_http_error() -> None:
    """Ошибка загрузки → SharePointError."""
    client = _client_with(lambda request: httpx.Response(403))
    try:
        with pytest.raises(SharePointError):
            client.upload_file("/specs", "a.xlsx", b"x")
    finally:
        client.close()


def test_empty_site_url_raises() -> None:
    """Пустой URL сайта → SharePointError."""
    with pytest.raises(SharePointError):
        SharePointClient("", "user", "pass")


def test_context_manager_closes_client() -> None:
    """Контекстный менеджер закрывает httpx-клиент."""
    client = _client_with(
        lambda request: httpx.Response(200, json={"d": {"results": []}})
    )
    assert client._client.is_closed is False
    with client as ctx:
        assert ctx is client
        assert ctx.list_files("/specs") == []
    assert client._client.is_closed is True
