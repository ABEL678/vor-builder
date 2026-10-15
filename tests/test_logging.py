"""Тесты для vor/utils/logging.py."""

from pathlib import Path

from loguru import logger

from vor.utils.logging import reset_logging, setup_logging


class TestSetupLogging:
    """Тесты для setup_logging."""

    def test_setup_creates_log_folder(self, tmp_path: Path):
        """setup_logging создаёт папку для логов."""
        reset_logging()
        log_file = tmp_path / "subfolder" / "test.log"
        setup_logging(level="DEBUG", log_path=log_file)
        assert log_file.parent.exists()
        reset_logging()

    def test_setup_creates_log_file(self, tmp_path: Path):
        """setup_logging создаёт файл лога при первой записи."""
        reset_logging()
        log_file = tmp_path / "test.log"
        setup_logging(level="DEBUG", log_path=log_file)
        logger.info("Тестовое сообщение")
        # loguru пишет асинхронно — принудительно сбрасываем
        logger.complete()
        assert log_file.exists()
        reset_logging()

    def test_double_setup_is_idempotent(self, tmp_path: Path):
        """Повторный вызов setup_logging не ломает логирование."""
        reset_logging()
        log_file = tmp_path / "test.log"
        setup_logging(level="DEBUG", log_path=log_file)
        setup_logging(level="DEBUG", log_path=log_file)
        logger.info("Сообщение после двойной настройки")
        logger.complete()
        assert log_file.exists()
        reset_logging()

    def test_log_file_contains_message(self, tmp_path: Path):
        """Файл лога содержит записанное сообщение."""
        reset_logging()
        log_file = tmp_path / "test.log"
        setup_logging(level="DEBUG", log_path=log_file)
        logger.info("Уникальное сообщение для теста")
        logger.complete()
        content = log_file.read_text(encoding="utf-8")
        assert "Уникальное сообщение для теста" in content
        reset_logging()


# ============================================
# КОНЕЦ ФАЙЛА
# ============================================
