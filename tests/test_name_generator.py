"""Тесты интерфейса NameGenerator (задача 1.13)."""

import pytest

from vor.models import Discipline, WorkItem, WorkType
from vor.name_generator import NameGenerator


@pytest.fixture
def sample_work_item() -> WorkItem:
    """Создать тестовый WorkItem."""
    return WorkItem(
        source_row_ids=[1, 2],
        discipline=Discipline.ВК,
        block="Трубопроводы",
        system="В1.2",
        work_name="",
        unit="м.п.",
        quantity=10.0,
        work_type=WorkType.MONTAGE,
        is_pnr=False,
        is_complex=False,
        has_insulation=False,
    )


def test_generate_is_abstract():
    """NameGenerator не должен позволять инстанциирование."""
    with pytest.raises(TypeError):
        NameGenerator()


def test_version_returns_str(sample_work_item: WorkItem) -> None:
    """version() должен возвращать str."""

    class _MockGenerator(NameGenerator):
        def generate(self, work_item: WorkItem) -> str:
            return ""

        def version(self) -> str:
            return "1.0"

    gen = _MockGenerator()
    assert isinstance(gen.version(), str)


def test_generate_returns_str(sample_work_item: WorkItem) -> None:
    """generate() должен возвращать str."""

    class _MockGenerator(NameGenerator):
        def generate(self, work_item: WorkItem) -> str:
            return "Монтаж"

        def version(self) -> str:
            return "1.0"

    gen = _MockGenerator()
    result = gen.generate(sample_work_item)
    assert isinstance(result, str)
    assert result == "Монтаж"
