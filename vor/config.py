"""Настройки приложения vor-builder.

Читаются из .env-файла через pydantic-settings.
Синглтон settings доступен из любого модуля.
"""

from pathlib import Path

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict

# Корень проекта — на 2 уровня выше config.py
PROJECT_ROOT = Path(__file__).parent.parent


class Settings(BaseSettings):
    """Настройки приложения.

    Все значения читаются из .env-файла.
    Значения по умолчанию указаны для локальной разработки.
    """

    model_config = SettingsConfigDict(
        env_file=PROJECT_ROOT / ".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    # --- SharePoint / Витрокад ---
    sharepoint_url: str = Field(
        default="",
        description="URL сайта SharePoint",
    )
    sharepoint_username: str = Field(
        default="",
        description="Логин SharePoint",
    )
    sharepoint_password: str = Field(
        default="",
        description="Пароль SharePoint",
    )
    sharepoint_specs_folder: str = Field(
        default="/Shared Documents/Спецификации",
        description="Папка со спецификациями",
    )

    # --- База данных ---
    db_path: str = Field(
        default="data/vor.db",
        description="Путь к файлу SQLite (относительно корня)",
    )

    # --- Логирование ---
    log_level: str = Field(
        default="INFO",
        description="Уровень логирования (DEBUG, INFO, WARNING, ERROR)",
    )
    log_path: str = Field(
        default="logs/vor-builder.log",
        description="Путь к файлу лога",
    )

    # --- LLM (этап 2) ---
    ollama_host: str = Field(
        default="http://localhost:11434",
        description="Адрес Ollama",
    )
    ollama_model: str = Field(
        default="qwen2.5:7b-instruct",
        description="Модель LLM",
    )

    # --- Приложение ---
    app_host: str = Field(
        default="localhost",
        description="Хост NiceGUI",
    )
    app_port: int = Field(
        default=8080,
        ge=1,
        le=65535,
        description="Порт NiceGUI",
    )
    storage_secret: str = Field(
        default="dev-secret",
        description="Секрет NiceGUI storage (env STORAGE_SECRET)",
    )

    # --- REST API (интеграция с СОД) ---
    vor_builder_api_token: str = Field(
        default="",
        description=(
            "Shared-токен REST API (env VOR_BUILDER_API_TOKEN). "
            "Пусто — API закрыт (401, fail-closed)"
        ),
    )

    # --- Вычисляемые пути ---

    @property
    def db_full_path(self) -> Path:
        """Полный путь к файлу БД."""
        return PROJECT_ROOT / self.db_path

    @property
    def log_full_path(self) -> Path:
        """Полный путь к файлу лога."""
        return PROJECT_ROOT / self.log_path


# Синглтон
settings = Settings()


# ============================================
# КОНЕЦ ФАЙЛА
# ============================================
