# RULES.md — правила кода vor-builder

> Правила стиля, именования, форматирования, тестов, git-коммитов.
> Читается после API.md.
> Обновляется при изменении правил.
> Обязательно к соблюдению для всех, кто пишет код в этом проекте
> (люди и ИИ).

**Версия:** 1.0
**Дата:** 14.10.2026

---

## 1. Общие принципы

1. **Читаемость важнее краткости.** Код читается в 10 раз чаще, чем
   пишется.
2. **Явное важнее неявного.** Никакой магии, никаких «умных» трюков.
3. **Простое важнее сложного.** Если можно решить задачу проще —
   решаем проще.
4. **Правило трёх.** Если код повторяется трижды — выносим в функцию.
5. **Не оптимизируем заранее.** Сначала работает, потом быстро.

---

## 2. Стиль кода

### 2.1. PEP 8

Соблюдаем PEP 8. Автоматически — через `black` и `ruff`.

**Основные правила:**

- Отступ — 4 пробела (не табы).
- Длина строки — до 88 символов (black по умолчанию).
- Пустые строки:
  - 2 между top-level функциями и классами.
  - 1 между методами класса.
- Пробелы вокруг операторов: `a = b + c`, не `a=b+c`.
- Пробелы после запятых: `func(a, b)`, не `func(a,b)`.
- Без пробелов внутри скобок: `func(a)`, не `func( a )`.

### 2.2. Форматирование

**Инструменты:**

- `black` — форматирование.
- `isort` — сортировка импортов.
- `ruff` — линтинг.

**Команды:**

    black vor/ tests/
    isort vor/ tests/
    ruff check vor/ tests/

**Настройки** — в `pyproject.toml` (создаётся позже):

    [tool.black]
    line-length = 88

    [tool.isort]
    profile = "black"
    line_length = 88

    [tool.ruff]
    line-length = 88

### 2.3. Импорты

**Порядок (isort):**

1. Стандартная библиотека (`os`, `sys`, `pathlib`).
2. Сторонние библиотеки (`pandas`, `pydantic`).
3. Локальные модули (`vor.models`, `vor.utils`).

**Пример:**

    # Стандартная библиотека
    from pathlib import Path
    from typing import Optional

    # Сторонние библиотеки
    import pandas as pd
    from pydantic import BaseModel
    from loguru import logger

    # Локальные модули
    from vor.models import SpecItem
    from vor.utils.text import clean_text

**Правила:**

- Не использовать `from x import *`.
- Не использовать относительные импорты (`from .models import ...`) —
  только абсолютные (`from vor.models import ...`).

---

## 3. Именование

### 3.1. Модули и пакеты

- `snake_case`.
- Понятные имена.

**Хорошо:** `spec_parser.py`, `name_generator.py`,
`excel_builder.py`.

**Плохо:** `sp.py`, `ng.py`, `eb.py`.

### 3.2. Классы

- `PascalCase`.
- Существительные.

**Хорошо:** `SpecItem`, `WorkItem`, `TemplateGenerator`.

**Плохо:** `spec_item`, `Workitem`, `TG`.

### 3.3. Функции и методы

- `snake_case`.
- Глаголы.

**Хорошо:** `parse_spec`, `normalize_diameter`, `generate_name`.

**Плохо:** `spec_parse`, `NormalizeD`, `gen`.

### 3.4. Переменные

- `snake_case`.
- Понятные имена.

**Хорошо:** `spec_items`, `discipline`, `validation_errors`.

**Плохо:** `si`, `d`, `errs`.

### 3.5. Константы

- `UPPER_SNAKE_CASE`.
- Модульный уровень.

**Хорошо:** `GENERATOR_TYPE`, `DEFAULT_DISCIPLINE`,
`MAX_ITERATIONS`.

**Плохо:** `generator_type`, `MaxIterations`.

### 3.6. Приватные

- Один подчёрк в начале: `_load_categorized`.
- Два подчёрка — для «магических» методов: `__init__`, `__repr__`.

### 3.7. Enum

- Имя класса — `PascalCase`.
- Значения — `UPPER_SNAKE_CASE`.

**Пример:**

    class WorkType(str, Enum):
        MONTAGE = "Монтаж"
        INSTALLATION = "Установка"
        PNR = "ПНР"

---

## 4. Docstrings

**Обязательно** для всех публичных:

- Модулей.
- Классов.
- Функций и методов.

**Формат** — Google-style.

**Пример функции:**

    def parse_spec(file_path: str) -> pd.DataFrame:
        """Распарсить спецификацию оборудования.

        Args:
            file_path: Путь к файлу xlsx.

        Returns:
            DataFrame с унифицированными колонками.

        Raises:
            FileNotFoundError: Если файл не найден.
            SpecParseError: Если структура СО не распознана.
        """
        ...

**Пример класса:**

    class SpecItem(BaseModel):
        """Позиция спецификации оборудования.

        Attributes:
            row_id: Номер строки в исходной СО.
            type_mark: Тип/марка (колонка C).
            quantity: Количество.
        """

        row_id: int
        type_mark: str
        quantity: float

**Пример модуля:**

    """Парсер спецификаций оборудования.

    Извлекает данные из xlsx, унифицирует структуру.
    """

**Не пишем** docstring для очевидного:

    # Плохо
    def add(a, b):
        """Сложить два числа."""
        return a + b

    # Хорошо (без docstring)
    def add(a, b):
        return a + b

---

## 5. Типизация

**Обязательна** для всех функций и методов.

**Используем** встроенные типы (Python 3.10+):

- `list[int]` вместо `List[int]`.
- `dict[str, int]` вместо `Dict[str, int]`.
- `int | None` вместо `Optional[int]`.

**Пример:**

    from typing import Any

    def normalize(
        items: list[SpecItem],
        discipline: str,
        *,
        strict: bool = False,
    ) -> list[SpecItem]:
        ...

    def find_block(
        item: SpecItem,
        rules: dict[str, Any],
    ) -> str | None:
        ...

**Pydantic-модели** типизируем полностью:

    class SpecItem(BaseModel):
        row_id: int
        section: str
        code: str
        type_mark: str
        name: str
        unit: str
        quantity: float
        note: str | None = None
        source_sheet: str

---

## 6. Обработка ошибок

### 6.1. Кастомные исключения

**Где:** `vor/exceptions.py`.

**Иерархия:**

    class VorBuilderError(Exception):
        """Базовое исключение проекта."""

    class SpecParseError(VorBuilderError):
        """Ошибка парсинга СО."""

    class NormalizationError(VorBuilderError):
        """Ошибка нормализации."""

    class ClassificationError(VorBuilderError):
        """Ошибка классификации."""

    class ValidationFailedError(VorBuilderError):
        """Ошибка валидации."""

    class SharePointError(VorBuilderError):
        """Ошибка SharePoint."""

### 6.2. Правила

- **Валидация данных** — через Pydantic Validator, не `try/except`.
- **Файловые ошибки** — `try/except` с логированием.
- **Бизнес-ошибки** — кастомные исключения.
- **Не глотать** исключения молча (`except: pass` — запрещено).
- **Не использовать** `except Exception` без логирования.

**Пример:**

    # Плохо
    try:
        df = pd.read_excel(path)
    except:
        pass

    # Хорошо
    try:
        df = pd.read_excel(path)
    except FileNotFoundError as e:
        logger.error("Файл не найден: {}", path)
        raise SpecParseError(f"Файл не найден: {path}") from e

---

## 7. Логирование

**Библиотека:** `loguru`.

**Уровни:**

- `logger.debug()` — детали для отладки.
- `logger.info()` — обычные операции.
- `logger.warning()` — некритичные проблемы.
- `logger.error()` — ошибки.
- `logger.critical()` — критические (приложение не может работать).

**Формат:**

    logger.info("Парсинг СО: {}", file_path)
    logger.warning("Пропущена строка: row_id={}", row_id)
    logger.error("Ошибка парсинга: {}", e)

**Правила:**

- `{}` вместо f-строк (loguru сам подставляет).
- Не логировать чувствительные данные (пароли, токены).
- Логировать начало и конец длительных операций.
- Не логировать в цикле то, что можно вынести наружу.

**Плохо:**

    for row in rows:
        logger.info("Обработка строки {}", row)  # 1000 логов

**Хорошо:**

    logger.info("Обработка {} строк", len(rows))
    for row in rows:
        process(row)
    logger.info("Готово")

---

## 8. Тесты

### 8.1. Что тестируем

**Обязательно:**

- Парсер СО.
- Нормализатор.
- Классификатор.
- Группировщик.
- Генератор наименований.
- Валидатор.
- Обогатитель.
- Сборщик Excel.
- Pipeline.

**Smoke-тесты (по возможности):**

- UI-страницы.
- Клиент SharePoint.

### 8.2. Что НЕ тестируем

- Pydantic-модели (они и так валидируются).
- Простые геттеры и сеттеры.
- Сторонние библиотеки.

### 8.3. Структура

**Где:** `tests/test_<модуль>.py`.

**Именование тестов:** `test_<что_проверяем>`.

**Пример:**

    # tests/test_normalizer.py
    import pytest
    from vor.normalizer import normalize_diameter

    def test_normalize_diameter_unicode():
        assert normalize_diameter("⌀15") == "DN15"

    def test_normalize_diameter_fraction():
        assert normalize_diameter('1/2"') == "DN15"

    def test_normalize_diameter_invalid():
        with pytest.raises(ValueError):
            normalize_diameter("abc")

### 8.4. Fixtures

**Где:** `tests/conftest.py`.

**Пример:**

    import pytest
    from pathlib import Path

    @pytest.fixture
    def sample_spec_path() -> Path:
        return Path("tests/fixtures/sample_spec.xlsx")

    @pytest.fixture
    def sample_items() -> list[SpecItem]:
        return [
            SpecItem(row_id=1, type_mark="Труба ⌀100", ...),
            SpecItem(row_id=2, type_mark="Кран шаровый DN25", ...),
        ]

### 8.5. Покрытие

**Цель:** ≥70% для бизнес-логики.

**Запуск:**

    pytest tests/ -v
    pytest tests/ --cov=vor --cov-report=html

---

## 9. Git

### 9.1. Ветки

**Формат:** `<тип>/<краткое-описание>`.

**Типы:**

- `feature/` — новая функциональность.
- `fix/` — исправление.
- `refactor/` — рефакторинг.
- `docs/` — документация.
- `test/` — тесты.
- `chore/` — рутина.

**Примеры:**

- `feature/spec-parser`
- `fix/column-c-extraction`
- `docs/architecture`

### 9.2. Коммиты

**Формат:** `<тип>: <краткое описание>`.

**Типы:**

- `feat:` — новая функциональность.
- `fix:` — исправление.
- `refactor:` — рефакторинг.
- `docs:` — документация.
- `test:` — тесты.
- `chore:` — рутина.
- `style:` — форматирование.

**Примеры:**

    feat: добавить парсер спецификаций
    fix: исправить извлечение колонки C
    docs: обновить CONTEXT.md
    test: добавить тесты для нормализатора
    refactor: вынести общую логику в utils

**Правила:**

- Один коммит — одно логическое изменение.
- Описание — в повелительном наклонении («добавить», а не «добавил»).
- Длина заголовка — до 72 символов.
- Тело (опционально) — через пустую строку после заголовка.

**Плохо:**

    fix
    update code
    ещё правки

**Хорошо:**

    fix: исправить извлечение колонки C

    Раньше парсер брал данные из колонки D (код обозначения),
    что приводило к неверным наименованиям. Теперь берём из C
    (тип/марка) согласно инструкции заказчика.

### 9.3. Что НЕ коммитить

- `.env` (секреты).
- `data/*.db` (база).
- `data/input/*.xlsx` (входные данные).
- `data/output/*.xlsx` (выходные данные).
- `logs/` (логи).
- `.venv/` (окружение).
- `__pycache__/` (кэш).
- `.idea/` (настройки IDE).

Всё это — в `.gitignore`.

### 9.4. Что коммитить

- Код (`vor/`, `tests/`, `app.py`, `main.py`).
- Справочники (`vor/references/*.yaml`).
- Документацию (`docs/context/*`, `README.md`, `AGENTS.md`,
  `HANDOFF.md`).
- Конфиги (`requirements.txt`, `.env.example`, `.gitignore`,
  `pyproject.toml`).

---

## 10. Что НЕ делать

### 10.1. Код

- ❌ Не использовать `from x import *`.
- ❌ Не использовать `except: pass`.
- ❌ Не использовать `try/except` для валидации (Pydantic Validator).
- ❌ Не использовать mutable default arguments (`def f(x=[])`).
- ❌ Не использовать `eval()` и `exec()`.
- ❌ Не использовать глобальные переменные для состояния.
- ❌ Не писать функции длиннее 50 строк без причины.
- ❌ Не писать вложенность глубже 3 уровней.

### 10.2. Архитектура

- ❌ Не импортировать из других проектов.
- ❌ Не использовать Streamlit (только NiceGUI).
- ❌ Не использовать облачные LLM (только локальные).
- ❌ Не объединять ячейки в Excel.
- ❌ Не использовать ALT+ENTER в ячейках.
- ❌ Не сортировать позиции ВОР иначе, чем в СО.
- ❌ Не извлекать из колонки D (только C).
- ❌ Не писать бизнес-логику в UI.
- ❌ Не работать с БД из UI напрямую.

### 10.3. Процесс

- ✅ Коммиты в `main` разрешены (разработчик один).
  Ветки — только для крупных экспериментов.
- ❌ Не делать большие коммиты.
- ❌ Не пропускать тесты для бизнес-логики.
- ❌ Не игнорировать линтер.
- ❌ Не писать код без плана.

---

## 11. Чек-лист перед коммитом

- [ ] Код работает (проверено вручную).
- [ ] Тесты зелёные (`pytest tests/ -v`).
- [ ] Линтер без ошибок (`ruff check vor/`).
- [ ] Форматирование применено (`black`, `isort`).
- [ ] Docstrings на месте (для публичных).
- [ ] Типизация на месте (для всех функций).
- [ ] Нет `print()` (используем `logger`).
- [ ] Нет закомментированного кода.
- [ ] Нет `TODO` без указания, кто и когда сделает.
- [ ] Обновлён `docs/context/TASKS.md`.
- [ ] Обновлён `docs/context/DATABASE.md` (если менялась схема).
- [ ] Обновлён `docs/context/API.md` (если менялись интерфейсы).
- [ ] Сделан коммит с правильным сообщением.

---

## 12. Полезные команды

    # Установка зависимостей
    .venv\Scripts\python.exe -m pip install -r requirements.txt

    # Форматирование
    black vor/ tests/
    isort vor/ tests/

    # Линтер
    ruff check vor/ tests/

    # Тесты
    pytest tests/ -v

    # Тесты с покрытием
    pytest tests/ --cov=vor --cov-report=html

    # Запуск приложения
    python app.py

    # CLI
    python main.py generate --spec data/input/СО.xlsx --discipline ВК

    # Git
    git status
    git add .
    git commit -m "feat: ..."
    git push

---

## 13. Ссылки

- CONTEXT.md — резюме проекта.
- ARCHITECTURE.md — архитектура.
- DATABASE.md — схема БД.
- API.md — интерфейсы.
- TASKS.md — статус.
- Дорожная карта — стратегия.
- ТЗ — техническое задание.

---

**Конец RULES.md.**
