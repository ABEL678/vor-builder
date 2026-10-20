# HANDOFF.md — эстафета между сессиями

> Файл-эстафета. Пишется по запросу человека или автоматически после
> каждой сессии/шага. Читается первым в новом чате. Позволяет
> продолжить работу без потери контекста.

**Дата:** 20.10.2026
**Сессия:** 1.10 (normalizer.py)
**Статус:** завершена

---

## 1. Что было в прошлых сессиях

**Сессия 1.8.3** (15.10.2026, loader.py + тесты):

- Создан `vor/references/loader.py`:
  - 6 загрузчиков (load_materials, load_diameters, load_units,
    load_blocks, load_templates, load_validators).
  - 3 поисковика (find_material, find_diameter, find_unit).
  - clear_cache для тестов.
  - Кэширование через functools.cache.
  - Поиск по подстроке (регистронезависимо).
- Создан `tests/test_references.py` — 22 теста.

**Этап 1, сессия 1.8.3 закрыта.**

---

## 2. Что делаем сейчас

**Сессия 1.10** (20.10.2026, normalizer.py):

- Создан `vor/normalizer.py`:
  - `normalize_items()` — нормализация списка SpecItem.
  - `normalize_item()` — нормализация одной позиции.
  - `_normalize_text_fields()` — clean_text() для всех текстовых полей.
  - `_normalize_unit()` — find_unit() для канонических единиц.
  - `_extract_material_and_diameter()` — find_material/find_diameter.
- Создан `tests/test_normalizer.py` — 11 тестов.
- Обновлён `vor/models.py`: добавлены поля `material`, `diameter` в SpecItem.
- Исправлен `vor/references/loader.py`: `find_unit()` сортирует по длине
  (длиннее первые), чтобы "м²" matched раньше "м".

**Этап 1, сессия 1.10 закрыта.**

---

## 3. Что дальше

**Этап 1. Ядро без LLM** (срок: 6–8 дней).

Прогресс: этап 0 — 100%, этап 1 — 48%.

**Следующая сессия:** 1.11 — classifier.py (классификатор).

---

## 4. Что дальше (задачи этапа 1)

- Создана папка проекта `C:\Users\ABEL\PycharmProjects\vor-builder`.
- Открыта в PyCharm.
- Настроено виртуальное окружение `.venv`.
- Создана структура папок.
- Создан `.gitignore`.
- Создан `.env.example`.
- Создан `requirements.txt`.
- Установлены зависимости.
- Создан `README.md`.
- Создан `AGENTS.md`.

**Сессия 0.2** (14.10.2026, документация):

- Созданы 7 файлов в `docs/context/`:
  - `README.md` (навигация).
  - `CONTEXT.md` (резюме).
  - `ARCHITECTURE.md` (архитектура).
  - `DATABASE.md` (схема БД).
  - `API.md` (интерфейсы).
  - `RULES.md` (правила кода).
  - `TASKS.md` (статус).

**Сессия 0.3–0.6** (14.10.2026):

- Создан `HANDOFF.md`.
- Создан `docs/Дорожная_карта_1.1.md` (14 разделов).
- Создан `docs/ТЗ_1.1.md` (13 разделов).
- Создан `docs/feedback/issues.yaml` (9 замечаний).
- Создан `pyproject.toml`.

**Сессия 0.7** (14.10.2026, завершение этапа 0):

- Удалены временные скрипты `_*.py`.
- Выполнен `git init`.
- Сделан первый коммит.
- Создан репозиторий на GitHub: `ABEL678/vor-builder`.
- Связаны локальный и удалённый репозитории.
- Первый push выполнен.

**Этап 0 полностью закрыт.**

**Сессия 1.1** (14.10.2026, Pydantic-модели):

- Создан `vor/models.py`:
  - Enum `WorkType` (MONTAGE, INSTALLATION, PNR, COMPLEX_TEST).
  - Enum `Discipline` (16 дисциплин).
  - Enum `Severity` (CRITICAL, WARNING, INFO).
  - Модель `SpecItem` (позиция СО).
  - Модель `WorkItem` (позиция ВОР).
  - Модель `ValidationError` (ошибка валидации).
- Создан `tests/test_models.py` (26 тестов, все зелёные).
- Применены black и ruff formatting.

**Сессия 1.2** (15.10.2026, настройки):

- Создан `vor/config.py`:
  - Класс `Settings` (pydantic-settings).
  - Поля: SharePoint, БД, логи, LLM, приложение.
  - Вычисляемые пути (db_full_path, log_full_path).
  - Синглтон `settings`.
- Создан `tests/test_config.py` (7 тестов, все зелёные).

**Сессия 1.3** (15.10.2026, исключения):

- Создан `vor/exceptions.py`:
  - Базовое `VorBuilderError`.
  - 9 подклассов: `SpecParseError`, `NormalizationError`,
    `ClassificationError`, `GroupingError`,
    `NameGenerationError`, `ValidationFailedError`,
    `EnrichmentError`, `ExcelBuildError`, `SharePointError`.
- Создан `tests/test_exceptions.py` (14 тестов, все зелёные).

**Сессия 1.4** (15.10.2026, логирование):

- Создан `vor/utils/logging.py`:
  - Функция `setup_logging()` — настройка loguru (консоль + файл).
  - Функция `reset_logging()` — для тестов.
  - Ротация 10 МБ, хранение 30 дней, сжатие zip.
- Создан `tests/test_logging.py` (4 теста, все зелёные).

**Сессия 1.5** (15.10.2026, утилиты текста):

- Создан `vor/utils/text.py`:
  - `clean_text()` — полная очистка (NFKC, гомоглифы, пробелы,
    точки, пунктуация).
  - `normalize_homoglyphs()` — латиница → кириллица.
  - `remove_extra_spaces()` — схлопывание пробелов.
  - `strip_punctuation()` — удаление пунктуации по краям.
  - `is_empty()` — проверка на пустоту.
  - Словарь `HOMOGLYPHS_LAT_TO_CYR` (18 символов).
- Создан `tests/test_text.py` (33 теста, все зелёные).

**Сессия 1.6** (15.10.2026, работа с датами):

- Создан `vor/utils/dates.py`:
  - `parse_date()` — парсинг даты из разных форматов
    (ДД.ММ.ГГГГ, ДД/ММ/ГГГГ, ISO, Excel serial, date,
    datetime).
  - `format_date()` — форматирование в ДД.ММ.ГГГГ.
  - `excel_serial_to_date()` — конвертация Excel serial в дату.
  - `date_to_excel_serial()` — обратная конвертация.
  - `is_valid_date()` — проверка на валидность.
- Создан `tests/test_dates.py` (27 тестов, все зелёные).

**Сессия 1.7.1** (15.10.2026, SQLite, часть 1):

- Создан `vor/db.py`:
  - Класс `Database` (обёртка над sqlite3).
  - DDL-схема (6 таблиц + 9 индексов).
  - Контекстный менеджер (`__enter__` / `__exit__`).
  - CRUD для `specifications`: `save_specification`,
    `get_specification`, `get_specification_by_code`,
    `list_specifications`, `delete_specification`.
  - Утилита `_row_to_dict` (парсинг JSON-полей).
- Создан `tests/test_db.py` (15 тестов, все зелёные, БД в памяти).

**Сессия 1.7.2** (15.10.2026, SQLite, часть 2):

- Дополнен `vor/db.py`:
  - CRUD для `vor_documents` (save_vor, get_vor,
    list_vor_by_spec, update_vor_status, delete_vor).
  - CRUD для `vor_traceability` (save_traceability,
    save_traceability_batch, get_traceability,
    get_spec_row_ids_for_vor_row).
  - CRUD для `vor_feedback` (save_feedback, get_feedback,
    list_feedback, mark_feedback_fixed, delete_feedback).
  - CRUD для `references_` (save_reference, get_reference,
    list_references, clear_references).
  - CRUD для `llm_cache` (get_llm_cache, save_llm_cache,
    clear_llm_cache, get_llm_cache_stats).
- Дополнен `tests/test_db.py` — итого 45–50 тестов.

⚠️ **Коммит не был сделан, код потерян.** Восстановлено
в сессии 1.7.2-fix (22 CRUD-метода + 37 тестов). Сессия 1.7
закрыта полностью.

**Сессия 1.7.2-fix** (15.10.2026, восстановление 1.7.2):

- Восстановлен `vor/db.py`: 22 CRUD-метода для 5 таблиц
  (vor_documents, vor_traceability, vor_feedback, references_,
  llm_cache).
- Дополнен `tests/test_db.py`: 37 новых тестов (итого 52).
- Починен `.gitignore`: убран HANDOFF.md из игнора.
- Усилен `AGENTS.md`: разделы «Контроль коммитов» и
  «Запрещённые git-команды».

**Сессия 1.8.1** (15.10.2026, YAML-справочники, часть 1):

- Создан пакет `vor/references/`:
  - `__init__.py` — пакетный файл с docstring.
  - `materials.yaml` — 6 материалов (нержавейка, оцинковка, углерод., медь, ПВХ, полипропилен) с алиасами.
  - `diameters.yaml` — 11 DN (15–200) с алиасами (⌀, Ø, D, DN, Ду, дюймы, размеры).
  - `units.yaml` — 7 единиц (м, м², м³, шт., компл., кг, т) с алиасами.
- Это первый из четырёх шагов сессии 1.8.

**Этап 1, сессии 1.8.1 и 1.7.2-fix закрыты.**

**Сессия 1.8.2** (15.10.2026, blocks/templates/validators ВК):

- Создан пакет `vor/references/blocks/` — blocks/ВК.yaml (6 блоков,
  учтены замечания №4, №5, №6).
- Создан пакет `vor/references/templates/` — templates/ВК.yaml
  (6 Jinja2-шаблонов, учтены замечания №7-9).
- Создан пакет `vor/references/validators/` — validators/ВК.yaml
  (9 правил валидации, учтены замечания №1-6).

**Этап 1, сессия 1.8.2 закрыта.**

**Сессия 1.8.3** (15.10.2026, loader.py + тесты):

- Создан `vor/references/loader.py`:
  - 6 загрузчиков (load_materials, load_diameters, load_units,
    load_blocks, load_templates, load_validators).
  - 3 поисковика (find_material, find_diameter, find_unit).
  - clear_cache для тестов.
  - Кэширование через functools.cache.
  - Поиск по подстроке (регистронезависимо).
- Создан `tests/test_references.py` — 22 теста.

**Этап 1, сессия 1.8.3 закрыта.**

---

## 2. Что делаем сейчас

**Сессия 1.10** (20.10.2026, normalizer.py):

- Создан `vor/normalizer.py`:
  - `normalize_items()` — нормализация списка SpecItem.
  - `normalize_item()` — нормализация одной позиции.
  - `_normalize_text_fields()` — clean_text() для всех текстовых полей.
  - `_normalize_unit()` — find_unit() для канонических единиц.
  - `_extract_material_and_diameter()` — find_material/find_diameter.
- Создан `tests/test_normalizer.py` — 11 тестов.
- Обновлён `vor/models.py`: добавлены поля `material`, `diameter` в SpecItem.
- Исправлен `vor/references/loader.py`: `find_unit()` сортирует по длине
  (длиннее первые), чтобы "м²" matched раньше "м".

**Этап 1, сессия 1.10 закрыта.**

---

## 3. Что дальше

**Этап 1. Ядро без LLM** (срок: 6–8 дней).

Прогресс: этап 0 — 100%, этап 1 — 52%.

**Следующая сессия:** 1.11 — classifier.py (классификатор).

Задачи этапа 1 (по порядку):

1. **1.1.** `vor/models.py` — Pydantic-модели.
2. **1.2.** `vor/config.py` — настройки (pydantic-settings).
3. **1.3.** `vor/exceptions.py` — кастомные исключения.
4. **1.4.** `vor/utils/logging.py` — настройка loguru.
5. **1.5.** `vor/utils/text.py` — `clean_text`, `normalize`.
6. **1.6.** `vor/utils/dates.py` — работа с датами.
7. **1.7.** `vor/db.py` — SQLite.
8. **1.8.1.** `vor/references/` — YAML-справочники
      (Часть 1: материалы, диаметры, единицы):
   - [x] `materials.yaml`
   - [x] `diameters.yaml`
   - [x] `units.yaml`
9. **1.8.2.** `vor/references/` — YAML-справочники
      (Часть 2: блоки, шаблоны, валидаторы ВК):
   - [x] `blocks/ВК.yaml`
   - [x] `templates/ВК.yaml`
   - [x] `validators/ВК.yaml`
10. **1.8.3.** `vor/references/loader.py` — модуль загрузки
       YAML-справочников (кэш, поиск по подстроке).
11. **1.8.4.** `tests/test_references.py` — тесты загрузчика (22 теста).
12. **1.9.** `vor/spec_parser.py` — парсер СО.
13. **1.10.** `vor/normalizer.py` — нормализатор.
14. **1.11.** `vor/classifier.py` — классификатор.
15. **1.12.** `vor/grouper.py` — группировщик.
16. **1.13.** `vor/name_generator/base.py` — интерфейс.
17. **1.14.** `vor/name_generator/template.py` — шаблоны.
18. **1.15.** `vor/validator.py` — валидатор.
19. **1.16.** `vor/enricher.py` — обогатитель.
20. **1.17.** `vor/excel_builder.py` — сборщик Excel.
21. **1.18.** `vor/pipeline.py` — оркестратор.
22. **1.19.** `main.py` — CLI.
23. **1.20.** Тесты.

Полный список — в `docs/context/TASKS.md`, раздел 3.

---

## 4. Что уже в контексте (не надо пересказывать)

- `docs/context/CONTEXT.md` — резюме проекта.
- `docs/context/ARCHITECTURE.md` — архитектура.
- `docs/context/DATABASE.md` — схема БД.
- `docs/context/API.md` — интерфейсы.
- `docs/context/RULES.md` — правила кода.
- `docs/context/TASKS.md` — статус.
- `docs/Дорожная_карта_1.1.md` — стратегия.
- `docs/ТЗ_1.1.md` — техническое задание.
- `docs/feedback/issues.yaml` — 9 замечаний заказчика.
- `AGENTS.md` — правила для ИИ.

---

## 5. Открытые вопросы / блокеры

- [ ] **Доступ к Витрокад** — креды, URL. Уточнить у заказчика.
- [x] **Восстановление 1.7.2** (22 CRUD-метода + 37 тестов) — завершено.
- [x] **1.8.2** — blocks/ВК.yaml, templates/ВК.yaml, validators/ВК.yaml — завершено.
- [ ] **Первая СО по ВК** — файл для тестов (этап 4).
- [ ] **GPU** — есть ли для этапа 6 (локальный LLM).
- [ ] **Версия Python** — 3.14 или 3.12 (проверить, что установлено
  в `.venv`).

---

## 6. Ключи / пути / команды

**Проект:**

    C:\Users\ABEL\PycharmProjects\vor-builder

**Виртуальное окружение:**

    .venv\Scripts\activate

**Запуск CLI (когда появится):**

    python main.py generate --spec <путь> --discipline ВК

**Запуск UI (когда появится):**

    python app.py

**Тесты:**

    pytest tests/ -v

**Линтер:**

    ruff check vor/ tests/

**Форматирование:**

    black vor/ tests/
    isort vor/ tests/

**Git:**

    git status
    git add .
    git commit -m "feat: ..."
    git push

**GitHub:**

    https://github.com/ABEL678/vor-builder

---

## 7. Как продолжить в новом чате

**Первое сообщение в новом чате с DeepSeek (или другим ИИ):**

    Привет. Продолжаем проект vor-builder.

    Прочитай (по порядку):
    1. HANDOFF.md — что было и что дальше.
    2. docs/context/CONTEXT.md — что за продукт.
    3. docs/context/TASKS.md — что сделано.
    4. docs/context/ARCHITECTURE.md — структура.
    5. AGENTS.md — правила для GigaCode.

    Дальше:
    - Этап 0 закрыт, начинаем этап 1.
    - Сессия 1.1: создать vor/models.py.
    - Твоя роль: дать GigaCode задачу, проверить результат.

    Продолжай.

---

## 8. Механизм обновления HANDOFF

**Когда обновлять:**

- После КАЖДОГО завершённого шага (автоматически).
- Перед завершением сессии в чате с ИИ.
- При приближении к лимиту контекста.
- По явному запросу человека.

**Что писать:**

- Что было сделано в текущей сессии/шаге.
- Что делаем сейчас (прогресс).
- Что дальше (следующие шаги).
- Открытые вопросы.
- Команды и пути.

**Кто пишет:**

- GigaCode — автоматически после каждого шага.
- Человек — вручную, если нужно.

**Правило (см. AGENTS.md, раздел «Автообновление контекста»):**

После завершения ЛЮБОГО шага (создание файла, добавление модуля,
реализация функции, исправление бага) GigaCode обязан:

1. Обновить `docs/context/TASKS.md` — отметить выполненное.
2. Обновить `HANDOFF.md` — записать, что было сделано.
3. Сделать git-коммит с осмысленным сообщением.
4. Выполнить git-push.

Без этого шаг считается незавершённым.

---

## 9. Ссылки

- `README.md` — общее описание проекта.
- `AGENTS.md` — правила для ИИ.
- `docs/context/README.md` — навигация по контексту.
- `docs/context/TASKS.md` — полный список задач.
- `docs/Дорожная_карта_1.1.md` — стратегия.
- `docs/ТЗ_1.1.md` — ТЗ.

---

**Конец HANDOFF.md.**
