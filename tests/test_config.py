"""Тесты для vor/config.py."""


from vor.config import PROJECT_ROOT, Settings, settings


class TestSettings:
    """Тесты для Settings."""

    def test_default_values(self):
        s = Settings()
        assert s.sharepoint_url == ""
        assert s.sharepoint_username == ""
        assert s.db_path == "data/vor.db"
        assert s.log_level == "INFO"
        assert s.ollama_host == "http://localhost:11434"
        assert s.ollama_model == "qwen2.5:7b-instruct"
        assert s.app_host == "localhost"
        assert s.app_port == 8080

    def test_app_port_range(self):
        s = Settings(app_port=9000)
        assert s.app_port == 9000

    def test_app_port_invalid(self):
        import pytest
        from pydantic import ValidationError

        with pytest.raises(ValidationError):
            Settings(app_port=0)

    def test_db_full_path(self):
        s = Settings(db_path="data/vor.db")
        expected = PROJECT_ROOT / "data" / "vor.db"
        assert s.db_full_path == expected

    def test_log_full_path(self):
        s = Settings(log_path="logs/test.log")
        expected = PROJECT_ROOT / "logs" / "test.log"
        assert s.log_full_path == expected

    def test_project_root_exists(self):
        assert PROJECT_ROOT.exists()
        assert PROJECT_ROOT.is_dir()

    def test_singleton_exists(self):
        assert settings is not None
        assert isinstance(settings, Settings)


# ============================================
# КОНЕЦ ФАЙЛА
# ============================================
