# ARCHITECTURE.md — архитектура проекта vor-builder

> Описание структуры, слоёв и технических решений.
> Читается после CONTEXT.md.
> Обновляется при архитектурных изменениях.

**Версия:** 1.0
**Дата:** 14.10.2026

---

## 1. Общая идея

`vor-builder` — **слоистое** приложение. Каждый слой знает только
о слоях ниже и не знает о слоях выше.

    ┌─────────────────────────────────────────────┐
    │              UI (NiceGUI)                    │
    │  specs.py │ generation.py │ validation.py   │
    │           │ feedback.py                     │
    └─────────────────────┬───────────────────────┘
                          ↓
    ┌─────────────────────────────────────────────┐
    │         Pipeline (оркестратор)               │
    │              pipeline.py                     │
    └─────────────────────┬───────────────────────┘
                          ↓
    ┌─────────────────────────────────────────────┐
    │            Ядро (бизнес-логика)              │
    │  spec_parser │ normalizer │ classifier       │
    │  grouper │ name_generator │ validator        │
    │  enricher │ excel_builder                    │
    └─────────────────────┬───────────────────────┘
                          ↓
    ┌─────────────────────────────────────────────┐
    │            Инфраструктура                    │
    │  db.py │ sharepoint/ │ utils/ │ references/  │
    └─────────────────────┬───────────────────────┘
                          ↓
    ┌─────────────────────────────────────────────┐
    │              Models (pydantic)               │
    │              models.py                       │
    └─────────────────────────────────────────────┘

**Главное правило:** ядро не знает про UI. UI не знает про
инфраструктуру. Всё общение — через Models.

---

## 2. Слои

### 2.1. UI (NiceGUI)

**Где:** `vor/ui/*.py`, `app.py`.

**Что делает:**

- Отображает данные пользователю.
- Принимает ввод.
- Вызывает `pipeline` для генерации ВОР.
- Сохраняет состояние в `app.storage.user`.

**Что НЕ делает:**

- Не работает с БД напрямую.
- Не вызывает парсер / нормализатор / классификатор напрямую.
- Не содержит бизнес-логики.

**Файлы:**

- `vor/ui/specs.py` — вкладка «Спецификации».
- `vor/ui/generation.py` — вкладка «Генерация ВОР».
- `vor/ui/validation.py` — вкладка «Валидация».
- `vor/ui/feedback.py` — вкладка «Замечания».
- `app.py` — точка входа, роутинг.

### 2.2. Pipeline (оркестратор)

**Где:** `vor/pipeline.py`.

**Что делает:**

- Получает задачу от UI («сгенерируй ВОР по СО такой-то»).
- Последовательно вызывает модули ядра.
- Собирает результат.
- Возвращает результат в UI.

**Что НЕ делает:**

- Не содержит бизнес-логики — только последовательность вызовов.
- Не работает с БД напрямую — через модули ядра.

**Схема:**

    def generate_vor(spec_path, discipline):
        df = spec_parser.parse(spec_path)
        df = normalizer.normalize(df)
        df = classifier.classify(df, discipline)
        df = grouper.group(df, discipline)
        df = name_generator.generate(df, discipline)
        errors = validator.validate(df, discipline)
        df = enricher.enrich(df, discipline)
        excel_builder.build(df, output_path, discipline)
        return df, errors

### 2.3. Ядро (бизнес-логика)

**Где:** `vor/*.py` (кроме `ui/`, `sharepoint/`, `utils/`, `db.py`).

**Что делает:**

- Парсит СО.
- Нормализует данные.
- Классифицирует позиции.
- Группирует позиции.
- Генерирует наименования.
- Валидирует результат.
- Обогащает (ПНР, комплексные).
- Собирает Excel.

**Что НЕ делает:**

- Не знает про UI.
- Не знает про NiceGUI.
- Не работает с БД напрямую (кроме случаев, когда нужен кэш LLM).

**Модули:**

- `vor/spec_parser/` — парсер СО (пакет: `parser.py`, `columns.py`,
  `sections.py`, `items.py`, `meta.py`, `excel.py`, `rooms.py`,
  `constants.py`).
- `vor/normalizer.py` — нормализатор.
- `vor/classifier.py` — классификатор.
- `vor/grouper.py` — группировщик.
- `vor/name_generator/*` — генераторы наименований.
- `vor/validator.py` — валидатор.
- `vor/enricher.py` — обогатитель.
- `vor/excel_builder.py` — сборщик Excel.

**Порядок validator → enricher.** Validator выполняется ДО
enricher: ПНР и «Участие в комплексном» строки ещё не созданы
на момент валидации. Это правильно — они генерируются
детерминировано и всегда корректны, валидировать их не нужно.

### 2.4. Инфраструктура

**Где:** `vor/db.py`, `vor/sharepoint/`, `vor/utils/`,
`vor/references/`.

**Что делает:**

- Работа с SQLite.
- Загрузка СО из SharePoint.
- Утилиты (текст, даты, логирование).
- Справочники (YAML).

**Файлы:**

- `vor/db/` — работа с SQLite (пакет: `core.py`, `schema.py`,
  `specs.py`, `vors.py`, `feedback.py`, `cache.py`).
- `vor/sharepoint/client.py` — клиент SharePoint.
- `vor/sharepoint/models.py` — модели SharePoint.
- `vor/utils/text.py` — `clean_text`, `normalize_homoglyphs`.
- `vor/utils/dates.py` — работа с датами.
- `vor/utils/logging.py` — настройка loguru.
- `vor/references/*.yaml` — справочники.

### 2.5. Models (pydantic)

**Где:** `vor/models.py`.

**Что содержит:**

- Pydantic-модели всех сущностей.
- Enum'ы (дисциплины, типы работ, severity).

**Правило:**

- Никакой логики — только структура данных.
- Никаких зависимостей, кроме `pydantic` и `stdlib`.

### 2.6. Сервисный слой (`vor/services/`)

**Где:** `vor/services/{specs,vors,generation,validation,feedback}.py`.

**Что делает:**

- Инкапсулирует работу UI с БД, парсером, пайплайном и сборщиком Excel.
- Возвращает данные/модели, не знает про NiceGUI.

**Правило:** UI-модули (`vor/ui/*.py`) импортируют только
`vor.services`, `vor.models` и `vor.ui.state` — не `vor.db`,
`vor.pipeline`, `vor.spec_parser`, `vor.excel_builder` и не `openpyxl`/
`sqlite3` напрямую.

**Исключения сервисного слоя:** `vor/services/errors.py`
(`ServiceError`, `SpecNotFoundError`, `SpecSourceMissingError`,
`SpecificationInUseError`).

### 2.7. REST API-слой (`vor/api_rest.py`)

**Где:** `vor/api_rest.py`; регистрируется в `app.py` на FastAPI-приложении
NiceGUI (`register_api(app)`).

**Что делает:**

- `GET /api/v1/health` → `{"status": "ok"}`.
- `POST /api/v1/generations` — СО → ВОР через существующий `pipeline.generate_vor`.
- Аутентификация: shared-токен в заголовке (`Authorization: Bearer` /
  `X-Vor-Token`), `hmac.compare_digest`, fail-closed 401; токен из env.
- Сериализация генераций мьютексом (одна SQLite-запись `vor.db`).
- Ядро и pipeline не меняет; `vor/services/*` не переписывает.

**Правило:** REST-слой зависит только от `vor.pipeline`, `vor.config`,
`vor.models`, `vor.exceptions` и `vor.services.specs` (каталог upload).

---

## 3. Поток данных

    [СО.xlsx или SharePoint]
            ↓
    [spec_parser] → DataFrame
            ↓
    [normalizer] → нормализованный DataFrame
            ↓
    [classifier] → DataFrame с дисциплиной, блоком, типом
            ↓
    [grouper] → сгруппированный DataFrame
            ↓
    [name_generator] → DataFrame с наименованиями
            ↓
    [validator] → DataFrame + список ошибок
            ↓
    [enricher] → DataFrame + ПНР + комплексные
            ↓
    [excel_builder] → ВОР.xlsx
            ↓
    [db.py] → сохранение в vor.db

---

## 4. Генератор наименований — ключевой интерфейс

**Идея:** интерфейс `NameGenerator` одинаковый на всех этапах.
Меняется только реализация.

### 4.1. Интерфейс

    # vor/name_generator/base.py
    from abc import ABC, abstractmethod
    from vor.models import WorkItem

    class NameGenerator(ABC):
        @abstractmethod
        def generate(self, work_item: WorkItem) -> str:
            ...

        @abstractmethod
        def version(self) -> str:
            ...

### 4.2. Реализации

**Этап 1 — `TemplateGenerator`:**

- Шаблоны (Jinja2) + `pymorphy3`.
- Покрытие: 80% типовых позиций.
- Без LLM.
- Файл: `vor/name_generator/template.py`.

**Этап 2 — `HybridGenerator`:**

- Шаблоны + LLM для сложных случаев.
- Клиент LLM: `CompanyLLMClient` (OpenAI-совместимый endpoint компании,
  настройки `llm_*` передаются из СОД в запросе генерации — ключ не
  хранится на диске) или локальный `OllamaClient` (CLI/REST без `llm_*`).
- Покрытие: 95–98%.
- Файл: `vor/name_generator/hybrid.py`, клиент компании —
  `vor/name_generator/company_llm.py`.
- UI: галочка «Использовать LLM (Ollama)» скрыта — из UI всегда шаблоны.

**Этап 3 — `FineTunedGenerator`:**

- Дообученная LLM (LoRA/QLoRA).
- Покрытие: 99%+.
- Файл: `vor/name_generator/fine_tuned.py` (будет создан).

### 4.3. Как выбирается генератор

В `pipeline.py` генератор выбирается параметром `generator_type`
(по умолчанию `"template"`):

    def generate_vor(..., generator_type: str = "template",
                     llm_config: CompanyLLMConfig | None = None):
        ...
        generator = _get_generator(discipline, generator_type,
                                   llm_config=llm_config)

Фабрика `_get_generator(discipline, generator_type, db_path, llm_config)`:
- `"template"` → `TemplateGenerator(discipline)`;
- `"hybrid"` → `HybridGenerator` с `CompanyLLMClient` (если передан
  `llm_config` от СОД) или с `OllamaClient` (этап 6);
- `"fine_tuned"` → `FineTunedGenerator` (этап 7).

Конфига `GENERATOR_TYPE` в `config.py` нет — тип передаётся
параметром.

**Ключевое:** `pipeline` не знает, какой генератор используется.
Работает через интерфейс.

---

## 5. Модели данных

Все модели — в `vor/models.py`.

### 5.1. SpecItem — позиция СО

    class SpecItem(BaseModel):
        row_id: int                    # прослеживаемость
        section: str                   # раздел/система
        code: str                      # код (колонка D)
        type_mark: str                 # тип/марка (колонка C)
        name: str                      # наименование
        unit: str                      # ед.изм.
        quantity: float                # количество
        note: Optional[str] = None
        source_sheet: str

### 5.2. WorkItem — позиция ВОР

    class WorkItem(BaseModel):
        source_row_ids: list[int]      # прослеживаемость
        discipline: Discipline
        block: str
        system: str
        work_name: str
        unit: str
        quantity: float
        work_type: WorkType
        is_pnr: bool = False
        is_complex: bool = False

### 5.3. ValidationError — ошибка валидации

    class ValidationError(BaseModel):
        rule_id: str
        severity: str                  # critical | warning | info
        message: str
        work_name: str
        source_row_ids: list[int]

---

## 6. Справочники (YAML)

**Где:** `vor/references/*.yaml`.

**Зачем:** правила, которые легко править без пересборки.

**Файлы:**

- `materials.yaml` — материалы (нерж., оцинк. → нержавеющая сталь).
- `diameters.yaml` — диаметры (⌀15, 15x1.5 → DN15).
- `units.yaml` — единицы измерения (м2, м² → м²).
- `blocks/<дисциплина>.yaml` — блоки дисциплины.
- `templates/<дисциплина>.yaml` — шаблоны наименований.
- `validators/<дисциплина>.yaml` — правила валидации.

**Формат:** YAML, читается через PyYAML.

---

## 7. Долгоживущее состояние (NiceGUI)

**Где:** `app.storage.user`.

**Зачем:** требование — «открыл СО, отредактировал, сгенерировал ВОР,
вернулся, данные на месте».

**Три уровня:**

- `app.storage.session` — временное (до закрытия вкладки).
- `app.storage.user` — постоянное (JSON-файл на диске).
- `app.storage.general` — глобальное (справочники, конфиг).

**Что храним в user:**

- Открытая СО.
- Текущая ВОР (до экспорта).
- Настройки пользователя.
- Список загруженных СО.

---

## 8. Работа с БД (SQLite)

**Где:** пакет `vor/db/` (фасад `vor/db/__init__.py` → `Database`).

**Таблицы:**

- `specifications` — загруженные СО.
- `vor_documents` — сгенерированные ВОР.
- `vor_traceability` — прослеживаемость «ВОР ↔ СО».
- `vor_feedback` — реестр замечаний.
- `references_` — справочники (кэш YAML).
- `llm_cache` — кэш LLM-ответов (этап 2).

**Подробнее:** см. `DATABASE.md`.

---

## 9. Клиент SharePoint

**Где:** `vor/sharepoint/` (`client.py`, `models.py`, `sync.py`) +
`vor/services/sharepoint.py`.

**Что делает:**

- Аутентификация (basic auth из настроек).
- Список файлов в папке (`list_files`).
- Скачивание файла (`download_file`).
- Загрузка файла (`upload_file`).
- Синхронизация `sync_specifications`: скачивание `.xlsx`, парсинг,
  сохранение в `vor.db` (через `vor.services.specs.import_spec_file`).

**Где используется:** CLI `load`, кнопка «Загрузить из SharePoint»
во вкладке «Спецификации».

**Библиотека:** httpx.

**Протокол:** SharePoint REST API.

---

## 10. Правила архитектуры

### 10.1. Зависимости

- UI зависит от Services и Models.
- Services зависит от Pipeline, Ядра и Infra (БД, парсер, сборщик Excel).
- Pipeline зависит от Ядра и Infra.
- Ядро зависит от Models и References.
- Infra зависит от Models.
- Models не зависит ни от чего (кроме pydantic и stdlib).

**Нарушение** — если UI импортирует `db.py` напрямую, или ядро
импортирует NiceGUI.

### 10.2. Именование

- Модули: `snake_case` (`spec_parser.py`).
- Классы: `PascalCase` (`SpecItem`).
- Функции и переменные: `snake_case` (`parse_spec`).
- Константы: `UPPER_SNAKE_CASE` (`GENERATOR_TYPE`).
- Приватные: с `_` в начале (`_load_categorized`).

### 10.3. Docstrings

Все публичные функции и классы — с docstring.

Формат:

    def parse_spec(file_path: str) -> pd.DataFrame:
        """Распарсить спецификацию оборудования.

        Args:
            file_path: Путь к файлу xlsx.

        Returns:
            DataFrame с унифицированными колонками.

        Raises:
            FileNotFoundError: Если файл не найден.
        """

### 10.4. Логирование

Все значимые операции — через `loguru`:

    from loguru import logger

    logger.info("Парсинг СО: {}", file_path)
    logger.warning("Пропущена строка {}", row_id)
    logger.error("Ошибка парсинга: {}", e)

**Уровни:**

- `DEBUG` — детали (для отладки).
- `INFO` — обычные операции.
- `WARNING` — некритичные проблемы.
- `ERROR` — ошибки.

### 10.5. Обработка ошибок

- Валидация — через Pydantic Validator, не `try/except`.
- Файловые ошибки — `try/except` с логированием.
- Ошибки бизнес-логики — кастомные исключения.

**Кастомные исключения:**

    # vor/exceptions.py
    class VorBuilderError(Exception):
        """Базовое исключение."""

    class SpecParseError(VorBuilderError):
        """Ошибка парсинга СО."""

    class ValidationFailedError(VorBuilderError):
        """Ошибка валидации."""

---

## 11. Что НЕ делаем

- ❌ Не используем Streamlit (только NiceGUI).
- ❌ Не храним креды/ключи LLM компании на диске: настройки LLM компании
  передаются СОД в запросе генерации (`llm_*`), ключ живёт только в
  памяти вызова.
- ❌ Не импортируем из других проектов.
- ❌ Не используем Celery, Redis, RabbitMQ.
- ❌ Не используем Docker (приложение локальное).
- ❌ Не объединяем ячейки в Excel.
- ❌ Не используем ALT+ENTER в ячейках.
- ❌ Не сортируем позиции ВОР иначе, чем в СО.
- ❌ Не извлекаем из колонки D (только C).
- ❌ Не пишем бизнес-логику в UI.
- ❌ Не работаем с БД из UI напрямую.
- ❌ Не используем `try/except` для валидации.

---

## 12. Расширение архитектуры

### 12.1. Новая дисциплина

1. Создать `vor/references/blocks/<дисциплина>.yaml`.
2. Создать `vor/references/templates/<дисциплина>.yaml`.
3. Создать `vor/references/validators/<дисциплина>.yaml`.
4. Добавить `<ДИСЦИПЛИНА>` в `Discipline` enum в `models.py`.
5. Добавить тесты.

**Код ядра не меняется.** Только справочники.

### 12.2. Новый тип работ

1. Добавить в `WorkType` enum в `models.py`.
2. Обновить справочники блоков (если нужно).
3. Добавить правила в валидатор.

### 12.3. Новый источник данных

1. Создать `vor/<источник>/client.py`.
2. Добавить парсер в `spec_parser.py` или создать отдельный.
3. Обновить pipeline.

---

## 13. Ссылки

- CONTEXT.md — резюме проекта.
- DATABASE.md — схема БД.
- API.md — интерфейсы (CLI, UI).
- RULES.md — правила кода.
- TASKS.md — статус.
- Дорожная карта — стратегия.
- ТЗ — техническое задание.

---

**Конец ARCHITECTURE.md.**
