"""Модели SharePoint (Витрокад)."""

from pydantic import BaseModel, ConfigDict


class SharePointFile(BaseModel):
    """Файл в папке SharePoint."""

    model_config = ConfigDict(extra="ignore")

    Name: str
    ServerRelativeUrl: str
    Length: int
    TimeLastModified: str
