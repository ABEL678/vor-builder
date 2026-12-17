"""Пакет интеграции с SharePoint (Витрокад)."""

from vor.sharepoint.client import SharePointClient
from vor.sharepoint.models import SharePointFile
from vor.sharepoint.sync import SyncResult, sync_specifications

__all__ = [
    "SharePointClient",
    "SharePointFile",
    "SyncResult",
    "sync_specifications",
]
