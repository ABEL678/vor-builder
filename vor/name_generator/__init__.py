"""Генераторы наименований ВОР.

Пакет содержит абстрактный базовый класс NameGenerator и
конкретные реализации (TemplateGenerator, HybridGenerator и др.).
"""

from vor.name_generator.base import NameGenerator
from vor.name_generator.company_llm import CompanyLLMClient, CompanyLLMConfig
from vor.name_generator.hybrid import HybridGenerator
from vor.name_generator.llm_client import OllamaClient
from vor.name_generator.template import TemplateGenerator

__all__ = [
    "NameGenerator",
    "TemplateGenerator",
    "HybridGenerator",
    "OllamaClient",
    "CompanyLLMClient",
    "CompanyLLMConfig",
]
