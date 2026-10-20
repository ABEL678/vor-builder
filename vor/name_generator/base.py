"""Абстрактный базовый класс для генераторов наименований ВОР.

Все конкретные генераторы (TemplateGenerator, HybridGenerator, FineTunedGenerator)
наследуются от NameGenerator и реализуют методы generate() и version().

Поток:
    grouper -> name_generator (цикл по WorkItem) -> validator

Пример:
    from vor.name_generator import NameGenerator
    from vor.models import WorkItem

    class MyGenerator(NameGenerator):
        def generate(self, work_item: WorkItem) -> str:
            return f"Монтаж {work_item.block}"

        def version(self) -> str:
            return "1.0"
"""

from abc import ABC, abstractmethod

from vor.models import WorkItem


class NameGenerator(ABC):
    """Базовый класс для генераторов наименований работ.

    Конкретные генераторы реализуют стратегию формирования work_name
    из WorkItem (шаблоны, LLM, fine-tuned модель и т.д.).
    """

    @abstractmethod
    def generate(self, work_item: WorkItem) -> str:
        """Сгенерировать наименование работы из WorkItem.

        Args:
            work_item: Позиция ВОР от группировщика.

        Returns:
            Сгенерированное наименование работы.
        """
        ...

    @abstractmethod
    def version(self) -> str:
        """Возвращает строковую версию генератора.

        Returns:
            Версия (напр. "1.0", "1.0-jinja2").
        """
        ...
