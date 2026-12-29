# TASKS.md — статус проекта vor-builder

> Что сделано, что в работе, что дальше.
> Читается после RULES.md.
> Обновляется после каждой сессии.

**Версия:** 1.7
**Дата:** 21.12.2026
**Текущий этап:** Этап 6 — локальный LLM (код готов; Ollama — на машине пользователя)
**Текущая сессия:** Блок D — HybridGenerator, OllamaClient, кэш LLM, UI/CLI (21.12.2026)
**Статус:** 795 passed, 0 failed; ruff clean; `main == origin/main`

---

## 1. Общий статус

    ┌─────────────────────────────────────────────────┐
    │  ЭТАП 0: Подготовка репозитория                 │
    │  ████████████████████████ 100%                  │
    └─────────────────────────────────────────────────┘
    ┌─────────────────────────────────────────────────┐
    │  ЭТАП 1: Ядро без LLM                           │
    │  ██████████████████████  100%                  │
    └─────────────────────────────────────────────────┘
    ┌─────────────────────────────────────────────────┐
    │  ЭТАП 2: UI на NiceGUI                          │
    │  ████████████████████████ 100%                  │
    └─────────────────────────────────────────────────┘
    ┌─────────────────────────────────────────────────┐
    │  ЭТАП 3: Интеграция с Витрокад                  │
    │  ██████████████████████░░  90%                  │
    └─────────────────────────────────────────────────┘
    ┌─────────────────────────────────────────────────┐
    │  ЭТАП 4: Пилот на ВК                            │
    │  ████████████░░░░░░░░░░░░  50%                  │
    └─────────────────────────────────────────────────┘

---

## 2. Этап 0. Подготовка репозитория

**Цель:** создать каркас проекта.

**Статус:** ✅ 100% (завершён).

### 2.1. Сделано

- [x] Создана папка проекта `C:\Users\ABEL\PycharmProjects\vor-builder`
- [x] Открыта в PyCharm
- [x] Настроено виртуальное окружение `.venv`
- [x] Создана структура папок:
  - [x] `data/input/`, `data/output/`
  - [x] `docs/context/`, `docs/feedback/`
  - [x] `logs/`
  - [x] `tests/`
  - [x] `vor/`, `vor/name_generator/`, `vor/sharepoint/`,
        `vor/utils/`
  - [x] `__init__.py` в Python-пакетах
  - [x] `.gitkeep` в `data/input/`, `data/output/`
- [x] Создан `.gitignore`
- [x] Создан `.env.example`
- [x] Создан `requirements.txt`
- [x] Установлены зависимости в `.venv`
- [x] Создан `README.md`
- [x] Создан `AGENTS.md`
- [x] Создан `docs/context/CONTEXT.md`
- [x] Создан `docs/context/ARCHITECTURE.md`
- [x] Создан `docs/context/DATABASE.md`
- [x] Создан `docs/context/API.md`
- [x] Создан `docs/context/RULES.md`
- [x] Создан `docs/context/TASKS.md` (этот файл)
- [x] Создан `docs/context/README.md`
- [x] Создан `HANDOFF.md`
- [x] Создан `docs/Дорожная_карта_1.1.md`
- [x] Создан `docs/ТЗ_1.1.md`
- [x] Создан `docs/feedback/issues.yaml`
- [x] Создан `pyproject.toml`
- [x] Удалены временные скрипты `_*.py`
- [x] Инициализирован git: `git init`
- [x] Сделан первый коммит
- [x] Создан репозиторий на GitHub: `ABEL678/vor-builder`
- [x] Связаны локальный и удалённый репозитории
- [x] Первый push выполнен

### 2.2. Осталось

Этап 0 полностью закрыт.

### 2.3. Критерии готовности этапа 0

- [x] Все файлы и папки из структуры созданы
- [x] Git инициализирован
- [x] Первый коммит сделан
- [x] Репозиторий на GitHub создан
- [x] Первый push выполнен
- [x] `docs/context/` содержит все 7 файлов
- [x] `HANDOFF.md` создан

---

## 3. Этап 1. Ядро без LLM

**Цель:** генерация ВОР через CLI без UI.

**Статус:** ✅ 100% (завершён).

**Срок:** 6–8 дней.

### 3.1. Задачи

- [x] **1.1.** `vor/models.py` — Pydantic-модели
- [x] **1.2.** `vor/config.py` — настройки (pydantic-settings)
- [x] **1.3.** `vor/exceptions.py` — кастомные исключения
- [x] **1.4.** `vor/utils/logging.py` — настройка loguru
- [x] **1.5.** `vor/utils/text.py` — `clean_text`,
      `normalize_homoglyphs`
- [x] **1.6.** `vor/utils/dates.py` — работа с датами
- [x] **1.7.** `vor/db.py` — SQLite (восстановлено: 22 CRUD-метода для 5 таблиц + 37 тестов)
- [x] **1.8.1.** `vor/references/` — YAML-справочники
      (Часть 1: материалы, диаметры, единицы):
  - [x] `materials.yaml`
  - [x] `diameters.yaml`
  - [x] `units.yaml`

- [x] **1.8.2.** `vor/references/` — YAML-справочники
      (Часть 2: блоки, шаблоны, валидаторы ВК):
  - [x] `blocks/ВК.yaml`
  - [x] `templates/ВК.yaml`
  - [x] `validators/ВК.yaml`

- [x] **1.8.3.** `vor/references/loader.py` — модуль загрузки
      YAML-справочников (кэш, поиск по подстроке).

- [x] **1.8.4.** `tests/test_references.py` — тесты загрузчика (22 теста).

- [x] **1.9.** `vor/spec_parser.py` — парсер СО (18 тестов).
      - Чтение через openpyxl + pandas
      - Автоопределение колонок (C/D приоритет)
      - Обработка объединённых ячеек
      - Fallback секций из колонки B
      - Отсев мусора (Итого, Всего, пустые)

- [x] **1.10.** `vor/normalizer.py` — нормализатор (11 тестов).
      - clean_text() для всех текстовых полей
      - find_unit() для канонических единиц (м2→м²)
      - find_material() для извлечения материала
      - find_diameter() для извлечения диаметра (DN)
      - SpecItem: добавлены поля material, diameter

- [x] **1.11.** `vor/classifier.py` — классификатор (14 тестов).
      - classify_items: определение блока по patterns из blocks/*.yaml.
      - block: str | None в SpecItem.
      - Первый совпавший по порядку YAML побеждает.
      - ClassificationError при отсутствии файла блоков.
- [x] **1.12.** `vor/grouper.py` — группировщик (13 тестов).
      - group_items: группировка по (block, section, type_mark.lower(), material, diameter, unit).
      - Коэффициент 7% только для труб/воздуховодов.
      - Поглощение изоляции в трубы (has_insulation=True).
      - Окожушка — отдельная WorkItem.
      - has_insulation: bool в WorkItem.
- [x] **1.13.** `vor/name_generator/base.py` — интерфейс
      `NameGenerator(ABC)` с `generate(work_item: WorkItem) -> str`
      и `version() -> str`.
- [x] **1.14.** `vor/name_generator/template.py` — генератор
      шаблонов (18 тестов).
      - Jinja2-рендеринг с StrictUndefined
      - pymorphy3 decline (material, item_name → род. падеж)
      - support_type маппинг (9 паттернов + fallback)
      - has_insulation post-processing
      - collapse whitespace
      - fallback: "{work_type}: {type_mark}"
- [x] **1.15.** `vor/validator.py` — валидатор (30 тестов).
      - 9 check-функций: must_contain_any, block_not_empty,
        material_present, diameter_present, quantity_positive,
        insulation_separate_line, block_is_valves,
        no_water_meter_block, order_preserved.
      - Два реестра: _CHECKS (item-level), _CHECKS_LIST (list-level).
      - validate(items, discipline) → list[ValidationError].
      - ORD-001: строгий `>` (не `>=`) для проверки порядка.
      - INS-001: проверка поглощения изоляции grouper'ом.
- [x] **1.16.** `vor/enricher.py` — обогатитель (16 тестов).
      - ПНР на индивидуальные испытания по каждой системе.
      - Участие в комплексном опробовании по каждой системе.
      - 2 × N строк, где N — число систем.
      - order_preserved пропускает is_pnr/is_complex.
- [x] **1.17.** `vor/excel_builder.py` — сборщик Excel (10 тестов).
- [x] **1.18.** `vor/pipeline.py` — оркестратор (9 тестов).
      - PipelineResult dataclass: work_items, validation_errors,
        output_path, spec_id, vor_id, metrics.
      - 8 шагов: spec_parser → normalizer → classifier → grouper →
        name_generator → validator → enricher → excel_builder.
      - Validator ДО enricher — ПНР/комплексные НЕ проходят валидацию.
      - _extract_spec_code — fallback spec_code из имени файла.
      - _get_generator — фабричная функция (template/hybrid/fine_tuned).
      - Интеграция с БД: save_specification → save_vor → save_traceability_batch.
      - build_vor возвращает (Path, traceability_rows).
- [x] **1.19.** `main.py` — CLI (команды `generate`, `validate`,
      `list`, `version`) — 9 тестов.
      - argparse subparsers: 4 команды (generate, validate, list, version).
      - `generate`: вызывает pipeline.generate_vor(), --no-db, --output, --generator.
      - `validate`: принимает --spec (СО), вызывает generate_vor() в памяти,
        читает validation_errors, выводит [RESULT] PASSED/FAILED.
      - `list`: читает БД, форматированная таблица ID/Шифр/Ревизия/Дисциплина/Дата.
      - `version`: хардкод "0.1.0" + "template-v1.0".
      - Обработка ошибок: VorBuilderError → код 2, общий → код 1.
      - --verbose: глобальный флаг, включает DEBUG.
- [x] **1.20.** Финальные тесты этапа 1 (359 тестов, ≥63).
      - `tests/test_integration.py` — 4 интеграционных теста.
      - pytest-cov установлен, покрытие ≥70%.
      - Финальная проверка: pytest, ruff, black, isort, main.py version.
      - Этап 1 закрыт.

### 3.2. Критерии готовности этапа 1

- [x] `python main.py generate --spec <СО_ВК.xlsx> --discipline ВК`
      работает
- [x] ВОР генерируется в `data/output/ВОР_ВК.xlsx`
- [ ] Покрытие шаблонов ≥80% (этап 4 — на реальной СО)
- [x] Валидатор ловит критические ошибки
- [x] Тесты зелёные (`pytest tests/ -v`)
- [x] Линтер без ошибок (`ruff check vor/`)

---

## 4. Этап 2. UI на NiceGUI

**Цель:** рабочее приложение с UI.

**Статус:** ✅ 100% (2.1–2.10 завершены; 17.12.2026).

**Срок:** 3–4 дня.

### 4.1. Задачи

- [x] **2.1.** `app.py` — каркас приложения
  - `vor/ui/__init__.py` (пустой)
  - `vor/ui/app.py` (ui = _ui)
  - `app.py` (ui.run + @ui.page('/') + 4 пустые вкладки-заглушки)
  - `tests/test_ui.py` (2 smoke-теста: app loads, 4 tabs)
  - pytest: `pytest_plugins = ["nicegui.testing.user_plugin"]`
  - `storage_secret` в `ui.run()` для `app.storage.user`
- [x] **2.2.** `vor/ui/specs.py` — вкладка «Спецификации»
  - `create_specs_tab() -> None` — таблица СО из БД
  - Колонки: ID, Шифр, Ревизия, Дата, Дисциплина, Позиций, Статус
  - Кнопки: «Обновить», «Загрузить из SharePoint» (placeholder), «Загрузить из файла» (placeholder)
  - Удаление через `ui.dialog` с подтверждением
  - Обновление таблицы: `table.rows = new_rows; table.update()`
  - `tests/test_ui.py` — 4 smoke-теста (2 новых)
- [x] **2.3.** `vor/ui/generation.py` — вкладка «Генерация ВОР»
  - `create_generation_tab() -> None` — ui.select для выбора СО,
    ui.radio для выбора генератора, ui.button «Сгенерировать»
    (asyncio.to_thread), ui.table с результатами
  - Placeholder для кнопки «Скачать XLSX» (2.9)
  - Проверка source_file на None (защита от этапа 3)
  - `tests/test_ui.py` — 2 smoke-теста (2 новых)
- [x] **2.4.** `vor/ui/validation.py` — вкладка «Валидация»
- [x] **2.5.** `vor/ui/feedback.py` — вкладка «Замечания»
  - `create_feedback_tab() -> None` — ui.select для выбора ВОР,
    форма (textarea, radio, input), таблица замечаний
  - Кнопки «Сохранить», «Отметить исправленным», «Удалить»
  - `db.list_vor_documents()` — список всех ВОР с spec_code
  - `tests/test_ui.py` — 2 smoke-теста (2 новых)
- [x] **2.6.** Долгоживущее состояние (`app.storage.user`).
  - Создан `vor/ui/state.py` (обёртка над `app.storage.user` с fallback
    через try/except + _fallback dict + приведение int↔str).
  - Подключено: selected_spec (generation.py, validation.py),
    generator_type (generation.py), selected_vor (feedback.py).
  - specs.py — только docstring: нет выбора СО.
  - 8 юнит-тестов + 2 smoke-теста. 379 тестов.
- [x] **2.7.** AG Grid (редактируемые таблицы) — `d78af05`, `c3886ad`
  (ранее было закрыто в коде, но не отражено в документации).
- [x] **2.8.** Прогресс-бар генерации (`progress_cb` шаги 0..8) —
  `e3a2014`, `3c15e11`.
- [x] **2.9.** Кнопка «Скачать XLSX» (`431d5ca`) — state.output_path,
  ui.download, guard, спиннер в finally.
- [x] **2.10.** Smoke-тесты UI завершены (`tests/test_ui.py` — 78 тестов:
  4 вкладки, состояние, AG Grid, прогресс-бар, скачивание, загрузка).
  Закрыто 17.12.2026 вместе с приёмкой этапа 2.

### 4.2. Критерии готовности этапа 2

- [x] `python app.py` запускает приложение
- [x] 4 вкладки работают (2.1 + 2.2 + 2.3 + 2.4 + 2.5)
- [x] Состояние сохраняется между сессиями (`app.storage.user` + `KEY_*`)
- [x] AG Grid позволяет редактировать таблицы (2.7)
- [x] Прогресс-бар отображается (2.8)

---

## 5. Этап 3. Интеграция с Витрокад

**Цель:** загрузка СО из SharePoint.

**Статус:** ⏳ 90% (клиент, модели, синхронизация, CLI `load`, кнопка UI
и тесты готовы; осталось проверить на реальном Витрокад — нужны креды).

**Срок:** 2–3 дня.

### 5.1. Задачи

- [x] **3.1.** `vor/sharepoint/models.py` — модели SharePoint
  (`SharePointFile`)
- [x] **3.2.** `vor/sharepoint/client.py` — клиент SharePoint (httpx:
  `list_files`, `download_file`, `upload_file`, контекст-менеджер)
- [x] **3.3.** `vor/sharepoint/sync.py` — синхронизация
  (`sync_specifications`, `SyncResult`) + `vor/services/sharepoint.py`
- [x] **3.4.** Команда CLI `load` (`--discipline`, `--folder`)
- [x] **3.5.** Тесты клиента (`tests/test_sharepoint_client.py` — 9,
  `tests/test_sharepoint_sync.py` — 7)

### 5.2. Критерии готовности этапа 3

- [ ] `python main.py load --discipline ВК` загружает СО из Витрокад
      (код готов; требуется получить креды/URL в `.env`)
- [x] СО сохраняется в `vor.db` (через `import_spec_file` в `sync`)
- [x] Тесты клиента зелёные

---

## 6. Этап 4. Пилот на ВК

**Цель:** первая готовая ВОР по ВК, принятая заказчиком.

**Статус:** ⏳ 50% (прогон реальной СО и сверка 9 замечаний — выполнены;
итерации и согласование с заказчиком — впереди).

**Срок:** 2–3 дня.

### 6.1. Задачи

- [x] **4.1.** Прогон реальной СО по ВК (17.12.2026: 3022 позиции СО →
  1362 WorkItem, 38 систем, 13 warning GEN-003 / 0 critical, «Прочее» — 0)
- [x] **4.2.** Сверка с 9 замечаниями заказчика (все 9 закрыты,
  см. `docs/feedback/issues.yaml` и `VERIFICATION.md`)
- [ ] **4.3.** Итерации по результатам сверки (при замечаниях заказчика)
- [ ] **4.4.** Согласование с заказчиком

### 6.1a. Верификация ВК

- [x] **2.12** — оформление по эталону + лист «Сопроводительная
  записка» + имя `ВОР-<spec_code>` (`b9c40bd`, `bae2c4e`).
- [x] **2.12-fix** — ревизия/дата/шифр из шапки СО (`24eeec7`).
- [x] **2.12-fix ч.2** — записка на русском без кодов + `--revision/--date`
  (`c4851c5`, `e4898db`).
- [x] **2.12-fix ч.3** — заливка блока ≠ заливка системы (`c7a9af0`).
- [x] **2.12-fix ч.4** — «Сопроводительная записка»: B=120, wrap_text
  (`46ff8e1`).
- [x] **2.12-fix ч.5** — «Сопроводительная записка»: `\n` и merge
  (`97d1ef8`).
- [x] **VER-011** — оформление (486 passed; 489 после 2.12-fix;
  499 после 2.12-fix ч.3–ч.5).

### 6.2. Критерии готовности этапа 4

- [ ] Все 9 замечаний закрыты
- [ ] Заказчик принял ВОР без критичных замечаний
- [ ] Трудозатраты на доработку ≤ 1 день

---

## 7. Этап 5. Масштабирование

**Статус:** ✅ 100% (справочники всех дисциплин готовы; состав блоков
типовой — уточняется по реальным СО заказчика).

**Срок:** по плану.

### 7.1. Дисциплины

- [x] ВК (пилот)
- [x] ОВ1 (отопление) — `blocks/templates/validators/ОВ1.yaml`,
      классификатор/группировщик, тесты `test_ov1.py` (17.12.2026)
- [x] ОВ2 (вентиляция), ОВ3 (кондиционирование), ОВ4 (противодымная
      вентиляция) — справочники `blocks/templates/validators/ОВ2–ОВ4.yaml`,
      маппинг блоков в `grouper` и категории в `spec_parser.constants`,
      тесты `test_ov234.py` (25 тестов, 21.12.2026).
- [x] АУПС (пожарная сигнализация), АУГПТ (газовое пожаротушение),
      ЭМ (электромонтаж) — справочники `blocks/templates/validators/АУПС.yaml`,
      `АУГПТ.yaml`, `ЭМ.yaml`; тесты `test_aups_augpt_em.py` (27 тестов).
- [x] СКС, АК, АСУД, АСУЭ — собственные наборы (СКС; АК/АСУД/АСУЭ —
      автоматика и контроль с блоком «Датчики и КИП»), тесты
      `test_other_disciplines.py` (26 тестов).
- [x] ЭК, ЭГ, ЭО — справочники на базе ЭМ (электрика).
- [x] ГПТ, ППА, СОУЭ — справочники (ГПТ ← АУГПТ, ППА ← АУПС,
      СОУЭ — собственный набор).
- [x] ВК1, ВК2, ТМ, ХЦ — справочники (ВК1/ВК2 ← ВК, ТМ ← ОВ1, ХЦ ← ОВ3).
- [x] `Discipline` enum дополнен: АСУД, АСУЭ, ВК1, ВК2, ТМ, ХЦ;
      паттерны разделов и категории — в `spec_parser.constants`.

---

## 8. Этап 6. Локальный LLM

**Статус:** ⏳ 85% (код, тесты и интеграция готовы; установка Ollama и
живая проверка — на машине пользователя).

**Срок:** 2–3 дня.

### 8.1. Задачи

- [ ] **6.1.** Установка Ollama (на машине пользователя)
- [ ] **6.2.** Загрузка Qwen2.5-7B-Instruct (`ollama pull`)
- [x] **6.3.** `vor/name_generator/llm_client.py` — `OllamaClient`
      (httpx → `/api/chat`, температура 0.1, валидация ответа, LLMError)
- [x] **6.4.** `vor/name_generator/hybrid.py` — `HybridGenerator`
      (шаблон → LLM → fallback; подключён в pipeline `_get_generator`)
- [x] **6.5.** Кэш LLM-ответов (`llm_cache` в БД, SHA-256 промпта+модели)
- [x] **6.6.** Few-shot примеры из `docs/feedback/issues.yaml`
      (фильтр по дисциплине)
- [x] **6.7.** Тесты (`test_llm_client.py` — 16, `test_hybrid_generator.py` — 7)
- [x] **6.8.** UI: галочка «Использовать LLM (Ollama)»; CLI `--generator hybrid`

### 8.2. Критерии готовности этапа 6

- [ ] Ollama работает локально (нужны 6.1–6.2 на машине пользователя)
- [x] Гибридный генератор подключён (шаблоны → LLM → fallback; покрытие
      на реальной СО проверить после установки Ollama)
- [x] Кэш работает (проверено тестами с MockTransport)

---

## 9. Этап 7. Fine-tune LLM

**Статус:** ⏳ 0% (не начат).

**Срок:** опционально, после накопления 500+ примеров.

### 9.1. Задачи

- [ ] **7.1.** Сбор размеченных примеров
- [ ] **7.2.** LoRA/QLoRA на Qwen2.5
- [ ] **7.3.** Оценка качества

---

## 10. Известные проблемы

- Нет (проект на этапе 2).

---

## 11. Открытые вопросы

- [ ] Доступ к Витрокад (креды, URL) — уточнить. Клиент, синхронизация,
  CLI `load` и кнопка UI готовы (17.12.2026); нужны SHAREPOINT_URL /
  SHAREPOINT_USERNAME / SHAREPOINT_PASSWORD в `.env` для живой проверки.
- [ ] Первая СО по ВК (файл для тестов) — получить.
- [x] **2.11j — spec_parser под позиционную схему СО — закрыто.**
  Позиционная схема ГОСТ 21.110 (A=№/раздел, B=наименование,
  C=тип/марка, D=код, F=ед., G=кол-во), fallback в `_detect_columns`,
  LRM-очистка секций, nan-fix. Реальная СО: 1680 позиций.
- [x] **2.11k — classifier / blocks/ВК.yaml — закрыто.**
  Расширены паттерны оборудования («установка», «шкаф управления»,
  «водоподготовк», «счетчик»), фитингов («фланец », «тройник»,
  «муфта», «колено», «вставка», «компенсатор»), арматуры
  («воздухоотводчик», «затвор», «регулятор», «вентиль»,
  «манометр»), изоляции («окожуш»). Реальная СО: 2509 из 3006
  классифицировано (было 1603), 497 неклассифицировано —
  сантехника, обсуждать отдельно.
- [x] **2.11j-fix — пустой type_mark сохраняется — закрыто.**
  `_validate_items` только предупреждает, строки не отбрасываются;
  в `_to_spec_items` fallback `type_mark = name`. Реальная СО:
  3006 позиций (было 1680).
- [x] **2.11k-fix — fallback block="Прочее" — закрыто.**
  `_create_work_item` подставляет «Прочее» + warning;
  `test_group_unclassified_fallback` добавлен.
- [x] **2.11m-fix — name в WorkItem + гомоглифы — закрыто.**
  `WorkItem.name`, `name=items[0].name`, `type_mark` из оригинала,
  `restore_latin_homoglyphs` для type_mark и name.
  `name_populated = 2388/2388`.
- [x] **2.11h — блоки по эталону + грамматика — закрыто.**
  6 блоков эталона, `_BLOCK_TO_WORK_TYPE`, шаблоны,
  `name_genitive` без снятия слов. 2388 WorkItem: 2324 шаблон /
  64 fallback.
- [x] **2.11q — валидация под блоки эталона — закрыто.**
  `block_allowed`, удалены VAL-002/INS-001, GEN-001 + «Устройство»,
  GEN-003/004 только трубы/изоляция, ORD-001 реально запускается.
  Ошибок 4801 → 566.
- [x] **2.11o — ⌀, материал, м.п. — закрыто.**
  Ч.1: DN 12/16/125/250/300, anchored `find_diameter`, канон
  «м.п.». Ч.2: +NiroSan/КС-сталь/ВЧШГ/PE-Xa, лемматизация
  `find_material`, `_filter_items` по целым словам (PE-Xa).
  Ч.3: GEN-003/004 только трубы `м.п.`, RWL/минерал →
  «Тепловая изоляция». Коммиты `e0b01d2`, `ca424f8`, `a7242ac`.
- [x] **2.11s — суффикс « с изоляцией» — закрыто.**
  Убран из `template.py`; изоляция поглощена, но в тексте
  не выводится (как в эталоне). Коммит `c821412`.
- [x] **2.11r — ORD-001 — закрыто.**
  `_group_key` += `name`; группа = только подряд идущие позиции.
  ORD-001 74 → **0 critical** без ослабления валидатора.
  WorkItem 2284 → 2868. Коммит `39d48ee`.
- [x] **2.11q-fix — GEN-003/004 — закрыто.**
  GEN-003 77 → 9, GEN-004 8 → 0. Все 9 — не трубы (подводки,
  гофра) + 1 полипропиленовая труба (прилагательное).
- [x] **2.11h-fix — прошивные маты — закрыто.**
  `_INSULATION_TYPES` + `прошивн`/`wired mat`/`мат`/`кф`.
  Окожушка — отдельная строка блока «Тепловая изоляция».
- [ ] **2.11e — ПНР с коротким кодом системы («В1»).**
- [x] **Push выполнен (закрыто 17.12.2026).** `main == origin/main`
  (`git rev-list --left-right --count main...origin/main` = `0 0`).
  Ветка `main-local` — устаревший резерв (`main...main-local` = `108 0`),
  уникальных коммитов нет.
- [ ] **13 warning (0 critical) — не ошибки.** GEN-003 у трубопроводов
  (гибкие подводки, гофра, патрубки, труба «полипропиленовая») —
  все входят в допустимые исключения VER-010.
- [x] **Этап 2 закрыт (17.12.2026):** 2.1–2.10 выполнены; 78 UI-тестов.
- [x] **Origin-портирование, шаг A — spec_layouts — закрыто.**
  `vor/references/spec_layouts.yaml` (шаблон из origin, только
  комментарии — hook), `loader.load_spec_layouts()` с
  `@functools.cache` + `clear_cache`, «ШАГ 0: YAML override» в
  `_detect_columns` (только при полном наборе 4 колонок).
  4 теста в `tests/test_references.py`. Поведение парсера не
  изменилось. Коммит `b722911`.
- [x] **Origin-портирование, шаг B — _absorb_insulation — закрыто.**
  Привязка по `diameter` вместо `section`: устранены баги
  «поглощается только последняя пара» и «нет сверки section».
  `_is_duct_cover` сохранён, `has_insulation` → `WorkItem` →
  « с изоляцией» только для «Трубопроводы». 118 строк изоляции
  поглощено (было 1). 2464 → 2347 WorkItem, ошибок 566 → 446.
  +2 теста, 2 обновлены. Коммит `8fa8300`.
- [ ] GPU (для этапа 6) — есть ли.
- [ ] Путь к репозиторию — `C:\Users\ABEL\PycharmProjects\vor-builder` (подтверждено).
- [x] GitHub-репозиторий — `ABEL678/vor-builder` (создан).

---

## 12. История обновлений

| Дата | Сессия | Что сделано |
|------|--------|-------------|
| 14.10.2026 | 0.1 | Создана структура папок, .gitignore, .env.example, requirements.txt, установлены зависимости, README.md, AGENTS.md |
| 14.10.2026 | 0.2 | Созданы CONTEXT.md, ARCHITECTURE.md, DATABASE.md, API.md, RULES.md, TASKS.md |
| 14.10.2026 | 0.3 | Создан docs/context/README.md, HANDOFF.md |
| 14.10.2026 | 0.4 | Созданы docs/Дорожная_карта_1.1.md, docs/ТЗ_1.1.md |
| 14.10.2026 | 0.5 | Создан docs/feedback/issues.yaml |
| 14.10.2026 | 0.6 | Создан pyproject.toml |
| 14.10.2026 | 0.7 | git init, первый коммит, репозиторий на GitHub, push |
| 14.10.2026 | 1.1 | Создан vor/models.py (Pydantic-модели), tests/test_models.py (26 тестов) |
| 15.10.2026 | 1.2 | Создан vor/config.py (настройки), tests/test_config.py (7 тестов) |
| 15.10.2026 | 1.3 | Создан vor/exceptions.py (9 исключений), tests/test_exceptions.py (14 тестов) |
| 15.10.2026 | 1.4 | Создан vor/utils/logging.py (настройка loguru), tests/test_logging.py (4 теста) |
| 15.10.2026 | 1.5 | Создан vor/utils/text.py (5 функций), tests/test_text.py (33 теста) |
| 15.10.2026 | 1.6 | Создан vor/utils/dates.py (5 функций), tests/test_dates.py (27 тестов) |
| 15.10.2026 | 1.7.1 | Создан vor/db.py (Часть 1: DDL, specifications), tests/test_db.py (15 тестов) |
| 15.10.2026 | 1.7.2 | Дополнен vor/db.py (Часть 2: vor_documents, vor_traceability, vor_feedback, references_, llm_cache), tests/test_db.py (итого 45–50 тестов) ⚠️ коммит не сделан, код потерян, восстановлено в 1.7.2-fix |
| 15.10.2026 | 1.8.1-пост-мортем | Обнаружена потеря коммита 1.7.2. Починены .gitignore и AGENTS.md.
| 15.10.2026 | 1.7.2-fix | Восстановлены 22 CRUD-метода (5 таблиц) + 37 тестов (итого 52). Зафиксированы .gitignore и AGENTS.md.
| 15.10.2026 | 1.8.1 | Создан пакет vor/references/, справочники materials.yaml (6 материалов), diameters.yaml (11 DN), units.yaml (7 единиц).
| 15.10.2026 | 1.8.2 | Созданы blocks/ВК.yaml (6 блоков), templates/ВК.yaml (6 шаблонов), validators/ВК.yaml (9 правил). Учтены замечания заказчика №1-9.
| 15.10.2026 | 1.8.3 | Создан loader.py (6 загрузчиков + 3 поиска + clear_cache) + tests/test_references.py (22 теста). |
| 20.10.2026 | 1.9 | Создан spec_parser.py (парсер СО) + tests/test_spec_parser.py (18 тестов). Автоопределение колонок, merged cells, секции, отсев мусора. |
| 20.10.2026 | 1.10 | Создан normalizer.py (нормализатор) + tests/test_normalizer.py (11 тестов). clean_text, find_unit, find_material, find_diameter. SpecItem: добавлены material, diameter. Исправлен loader.py (find_unit: сортировка по длине). |
| 20.10.2026 | 1.11 | Создан classifier.py (классификатор) + tests/test_classifier.py (14 тестов). classify_items: определение блока по patterns. SpecItem: добавлено block: str | None. |
| 20.10.2026 | 1.12 | Создан grouper.py (группировщик) + tests/test_grouper.py (13 тестов). group_items: группировка по ключу, 7% для труб, поглощение изоляции, has_insulation в WorkItem. |
| 20.10.2026 | 1.13 | Создан name_generator/base.py (ABC NameGenerator) + tests/test_name_generator.py (3 теста). Интерфейс: generate(work_item: WorkItem) -> str, version() -> str. Обновлён ARCHITECTURE.md (раздел 4). |
| 20.10.2026 | 1.14 | Создан name_generator/template.py (TemplateGenerator) + tests/test_template_generator.py (18 тестов). Jinja2-шаблоны, pymorphy3 decline, support_type маппинг, has_insulation post-processing, fallback. Обновлены models.py (type_mark, material, diameter) и grouper.py (передача новых полей). |
| 20.10.2026 | 1.15 | Создан validator.py (9 check-функций + validate) + tests/test_validator.py (30 тестов). Два реестра: _CHECKS (item-level) + _CHECKS_LIST (list-level для order_preserved). ORD-001: строгий `>`. INS-001: проверка поглощения изоляции grouper'ом. |
| 21.10.2026 | 1.16 | Создан enricher.py (enrich_items + внутренние функции) + tests/test_enricher.py (16 тестов). ПНР на индивидуальные испытания + участие в комплексном опробовании по каждой системе (2 × N строк). order_preserved пропускает is_pnr/is_complex. Исправлен validator.py (_order_preserved: skip PNR/complex). |
| 21.10.2026 | 1.17 | Создан excel_builder.py (build_vor + 4 вспомогательные) + tests/test_excel_builder.py (10 тестов). Сборка Excel по формату заказчика: 5 колонок, иерархия раздел→блок→позиция, пустые A/B, жирные разделители. |
| 22.10.2026 | 1.18 | Создан pipeline.py (generate_vor + PipelineResult + вспомогательные) + tests/test_pipeline.py (9 тестов). Оркестратор: 8 шагов, validator ДО enricher (ПНР не проверяются), _extract_spec_code fallback, _get_generator фабрика, интеграция с БД. Обновлён excel_builder.py: build_vor возвращает (Path, traceability_rows). Обновлён test_excel_builder.py (11 тестов). |
| 22.10.2026 | 1.19 | Создан main.py (CLI) + tests/test_main.py (9 тестов). 4 команды: generate (--spec, --discipline, --output, --generator, --no-db), validate (--spec, --discipline), list (--discipline), version. Обработка ошибок → коды возврата. loguru для логов, print для вывода. Ruff/black/isort чистые. |
| 22.10.2026 | 1.20 | Финальные тесты этапа 1. pytest-cov установлен. tests/test_integration.py (4 теста: реалистичный xlsx, пустой xlsx, с БД, CLI subprocess). 359 тестов всего (≥63 ✅). Покрытие ≥70%. ruff/black/isort чистые. main.py version работает. Этап 1 закрыт.
| 22.10.2026 | 2.1 | Каркас UI (NiceGUI). Созданы: vor/ui/__init__.py, vor/ui/app.py, app.py (4 вкладки-заглушки), tests/test_ui.py (2 smoke-теста через pytest plugin). pytest: pytest_plugins = ["nicegui.testing.user_plugin"], main_file = "app.py". storage_secret в ui.run(). 361 тест. Этап 2: 0% → 10%.
| 22.10.2026 | 2.2 | Вкладка «Спецификации» (2.2). Создан `vor/ui/specs.py`: таблица СО из БД (7 колонок: ID, Шифр, Ревизия, Дата, Дисциплина, Позиций, Статус), кнопки «Обновить»/«Загрузить из SharePoint»/«Загрузить из файла», удаление через dialog. Обновлён `app.py` (импорт create_specs_tab). 4 smoke-теста в `tests/test_ui.py`. 363 теста зелёных. Этап 2: 10% → 20%.
| 22.10.2026 | 2.3 | Вкладка «Генерация ВОР» (2.3). Создан `vor/ui/generation.py`: ui.select для выбора СО, ui.radio для выбора генератора, ui.button «Сгенерировать» (asyncio.to_thread), ui.table с результатами, placeholder для «Скачать XLSX». Обновлён `app.py`. 2 smoke-теста в `tests/test_ui.py`. 365 тестов зелёных. Этап 2: 20% → 30%.
| 22.10.2026 | 2.4 | Вкладка «Валидация» (2.4). Создан `vor/ui/validation.py`: ui.select для выбора СО, ui.button «Проверить» (async def on_check_click), ui.table с ошибками валидации (Строка/Правило/Severity/Сообщение), ui.notify с итогом. Обновлён `app.py` (замена заглушки). 2 smoke-теста в `tests/test_ui.py`. 367 тестов зелёных. Этап 2: 30% → 40%. |
| 22.10.2026 | 2.5 | Вкладка «Замечания» (2.5). Создан `vor/ui/feedback.py`: ui.select для выбора ВОР, форма (textarea, radio, input), таблица замечаний, кнопки «Сохранить»/«Отметить исправленным»/«Удалить». Добавлен `db.list_vor_documents()`. Обновлён `app.py` (замена заглушки). 2 smoke-теста в `tests/test_ui.py`. 369 тестов зелёных. Этап 2: 40% → 50%. |
| 22.10.2026 | 2.6 | Долгоживущее состояние. Создан `vor/ui/state.py` (обёртка над `app.storage.user` с fallback через try/except + _fallback dict + приведение int↔str). Подключено: selected_spec (generation.py, validation.py), generator_type (generation.py), selected_vor (feedback.py). specs.py — только docstring. 8 юнит-тестов + 2 smoke-теста. 379 тестов. Этап 2: 50% → 60%. |
| 26.10.2026 | 2.11g | Исправлены дефекты enricher.py: П9-1 (система с ПНР пропускалась целиком → недостающая строка пары не создавалась; теперь ПНР и участие добавляются независимо) и П9-2 (_interleave_after_system вставлял строки счётчиками в порядке последнего появления системы при списках в порядке первого → при A, B, A путаница; теперь словари `{system: item}`). Мёртвый код (`systems_order`, `seen`) удалён. `tests/test_enricher.py`: +4 теста (20 всего: missing_complex, missing_pnr, interleaved_systems, no_duplicates). 383 теста зелёных, ruff/black/isort чистые. Синтетика 200 позиций / 40 систем → 40 ПНР + 40 участий. Реальная проверка на СО заблокирована spec_parser.py (позиционная схема без заголовков: `unit=""`, `quantity=nan`) — открыт вопрос 2.11j. |
| 26.10.2026 | 2.11j | `spec_parser.py` под ГОСТ 21.110: добавлена `_detect_columns_positional` (name=1, type_mark=2, code=3, unit=5, quantity=6) и fallback в `_detect_columns`; `_detect_sections(df, col_map)` игнорирует колонку A и чистит LRM/RLM; `_validate_items` возвращает df и не падает на пустом type_mark; секции пропускаются в `_extract_items`; `_filter_items` — новая формула валидности (У-2); `_to_spec_items` — nan-fix (У-1) и пропуск пустой unit/quantity=0; код из D извлекается. Исправлено дублирование названий секций при merged cells. +4 теста позиционной схемы. 387 тестов зелёных, ruff чистый. Реальная СО: 1680 позиций, 0 пропущено. Генерация упала в classifier.py/grouper.py (`block=""`, 691 не классифицировано) — открыты 2.11k и 2.11j-fix (1326 из 3022 отброшено из-за пустого type_mark). |
| 26.10.2026 | 2.11j-fix | `_validate_items` больше не отбрасывает позиции с пустым `type_mark` (только warning); в `_to_spec_items` fallback `type_mark = name`. Тесты `test_parse_empty_type_mark` и `test_parse_positional_empty_type_mark` обновлены. Реальная СО: 3006 позиций (было 1680). 388 тестов зелёных. |
| 26.10.2026 | 2.11k | Расширены паттерны `blocks/ВК.yaml`: equipment («установка», «шкаф управления», «водоподготовк», «счетчик»), fittings («фланец », «тройник», «муфта», «колено», «вставка», «компенсатор», «отводы»), valves («воздухоотводчик», «затвор», «регулятор», «вентиль», «манометр»), insulation («окожуш»). Уточнены «отвод » и «фланец » из-за коллизий с «воздухоотводчик»/«межфланцевый». +тест `test_classify_new_vk_patterns`. Классификация: 2509 из 3006 (было 1603), 497 неклассифицировано (сантехника — отдельно). Открыт 2.11k-fix (fallback block="Прочее"). |
| 26.10.2026 | 2.11m-fix | `WorkItem.name` (models.py), `grouper.py`: `name=items[0].name`, `type_mark` из оригинала (регистр Hydro-ME), `normalizer.py`: `restore_latin_homoglyphs` для type_mark и name (mixed-script токены). `name_populated = 2388/2388`. Тесты grouper на name/регистр. |
| 26.10.2026 | 2.11h | `blocks/ВК.yaml` — 6 блоков эталона (Оборудование, Трубопроводная арматура, Водомерные узлы, Трубопроводы, Тепловая изоляция, Санитарные приборы), «Крепёж» удалён. `_BLOCK_TO_WORK_TYPE` синхронизирован, `_absorb_insulation` на новое имя. `template.py`: убрано снятие «Установка/Монтаж/Устройство», `name_genitive` склоняет name целиком (стоп на предлогах, nomn для прилагательных), первая буква строчная кроме аббревиатур. `templates/ВК.yaml` — 6 шаблонов. Fallback 64 из 2388 WorkItem. |
| 26.10.2026 | 2.11q | Валидаторы под блоки эталона: VAL-001 `block_allowed` (6 блоков + Прочее), удалены VAL-002 и INS-001, GEN-001 + «Устройство», GEN-003/004 только «Трубопроводы»/«Тепловая изоляция». `validate()` теперь запускает ORD-001 (было молча пропускался из-за _CHECKS/_CHECKS_LIST). Ошибок 4801 → 566 (−88%): GEN-003 437, ORD-001 69, GEN-004 60. 403 теста зелёных. |
| 27.10.2026 | шаг A | Origin-портирование, шаг A: `vor/references/spec_layouts.yaml` (шаблон из origin — только комментарии, данных нет), `loader.load_spec_layouts()` (`@functools.cache`, фильтр 4 ключей, пустой файл/YAML-ошибка → None) + `clear_cache`, «ШАГ 0: YAML override» в `_detect_columns` (возврат только при полном наборе колонок). 4 теста в `tests/test_references.py`. Поведение парсера не изменилось (3006 позиций, 0 пропущено). Коммит `b722911`. |
| 27.10.2026 | шаг B | Origin-портирование, шаг B: `_absorb_insulation` привязывает по `diameter` (`key[4]`), а не по `section`; цикл по всем диаметрам (устранён баг «поглощается только последняя пара»), сверка пары по диаметру (устранён баг «нет сверки section»). `material` не используется — у изоляции и труб почти нет общих значений (по диаметру покрыты 9/9). `_is_duct_cover` сохранён (окожушка — отдельная WorkItem), `has_insulation` → `WorkItem` → « с изоляцией» только для «Трубопроводы». Поглощено 118 строк изоляции (было 1). 2464 → 2347 WorkItem, ошибок 566 → 446 (−120). `tests/test_grouper.py`: +2 теста, 2 обновлены; `TestHasInsulation` не менялся. 409 passed. Коммит `8fa8300`. Открыт 2.11s (суффикс « с изоляцией»), push отложен. |
| 27.10.2026 | 2.11o ч.1 | `diameters.yaml` +12/16/125/250/300; `find_diameter` — longest-first + anchored `(?<!\d)…(?!\d)` + `\s*` после ⌀; `units.yaml` canonical «м.п.» (алиас «м»); `find_unit` — глобальный longest-first (иначе «м2» ловился как «м.п.»). Ошибок 446 → 434 (GEN-004 60 → 40). Коммит `e0b01d2`. |
| 27.10.2026 | 2.11o ч.2 | `materials.yaml` +NiroSan, коррозионно-стойкая сталь, ВЧШГ, PE-Xa (+ родительные алиасы, «стальной», «нпвх»); `find_material` — лемматизация pymorphy3 по всем разборам (`стали` → `сталь`, не глагол `стать`), поиск последовательности лемм; `normalizer` fallback на name; `spec_parser._filter_items` — ключевые слова по целым словам (`сшитого` ⊅ `итого`, PE-Xa ⌀16/20/25/32 вернулись). GEN-003 320 → 183; ошибок 434 → 297; WorkItem 2369 → 2382. Коммит `ca424f8`. |
| 27.10.2026 | 2.11o ч.3 | `validators/ВК.yaml`: GEN-003 только «Трубопроводы», GEN-004 — «Трубопроводы» + `units: [м.п.]`; `validator._diameter_present` учитывает units; `blocks/ВК.yaml` — insulation +`минераловат`/`цилиндр`/`rwl`/`кф`/`прошивн`, pipes — `трубопровод ` с пробелом. RWL/минерал (100 SpecItem) → «Тепловая изоляция», 0 фальшивых труб; GEN-003 183 → 55, GEN-004 40 → 6; ошибок 297 → 135; WorkItem 2382 → 2284 (поглощение). Коммит `a7242ac`. |
| 27.10.2026 | 2.11s | Убран суффикс « с изоляцией» из `template.py`: изоляция поглощена (`has_insulation=True`), но в `work_name` не выводится — как в эталоне (замечание №3 — про структуру, не текст). `TestHasInsulation` обновлён. 409 passed. Коммит `c821412`. |
| 27.10.2026 | 2.11r | `_group_key` += `name.strip().lower()`; `group_items` группирует только подряд идущие позиции (при смене ключа — новая группа; служебный segment-id для `_absorb_insulation`). `source_row_ids` — непрерывный отрезок. ORD-001 **74 → 0 critical** без ослабления валидатора. WorkItem 2284 → 2868 (отводы по углам, фланцы PN10/PN16, SML/Smart SML — отдельно). 438 passed. Коммит `39d48ee`. |
| 27.10.2026 | 2.11t | `_decline_genitive` не склоняет аббревиатуры (ВЧШГ, ПЭ, ПВХ); `_INSULATION_TYPES` +`прошивн`/`wired mat`/`мат`/`кф` → «прошивными матами»; `materials.yaml` +чугун (SML/BML/KML); `diameters.yaml` +89/108/110/160. GEN-003 77 → 9, GEN-004 8 → 0; ошибок 85 → 9 (0 critical); WorkItem 2868 → 2862. 447 passed. Коммит `2d10de5`. |
| 27.10.2026 | 2.12 | оформление по эталону (шапка C-E, A/B hidden, ширины), лист «Сопроводительная записка», имя ВОР-<spec_code>. 486 passed. |
| 27.10.2026 | 2.12-fix | ревизия/дата/шифр — из шапки СО (РЕВ. 01 / 2026-10-07). |
| 27.10.2026 | 2.12-fix ч.3 | блоки FFDEEBF7, системы FFFFE699 (как эталон). 494 passed. |
| 27.10.2026 | 2.12-fix ч.4 | «Сопроводительная записка»: B=120, wrap_text, без обрезки. 497 passed. |
| 27.10.2026 | 2.12-fix ч.5 | «Сопроводительная записка»: \n и merge (только этот лист; ВОР — без). 499 passed. |
| 22.10.2026 | 2.9 | Кнопка «Скачать XLSX» + `state.output_path` + спиннер в finally. 503 passed. |
| 27.10.2026 | 2.7–2.8 | AG Grid (редактирование, пересборка XLSX, `KEY_WORK_ITEMS`), прогресс-бар (`progress_cb` 0..8). |
| 27.10.2026 | БД/UI | `spec_items` + `vor_items` + CRUD, каскадное удаление, загрузка из БД, UI P0-фиксы (SharePoint/Гибрид скрыты, loguru-sink, state). |
| 27.10.2026 | замечания | Блоки по эталону: «Арматура и КИП», «Тепловая изоляция трубопроводов», «Водомерные узлы» убраны; «Покрытие» (окожушка); санприборы + `room`. |
| 28.10.2026 | фиксы | Дедупликация (санприборы, PE-Xa, фланцы), изоляция м.п., классификация «Покрытие». 615 passed. |
| 17.12.2026 | Блок A | Синхронизация HANDOFF/TASKS/CONTEXT, чистка мусорных файлов, проверка веток (`main == origin/main`), push. |
| 17.12.2026 | Блок B (п.4) | Создан сервисный слой `vor/services/` (`specs`, `vors`, `generation`, `validation`, `feedback`, `errors`). UI (`specs.py`, `generation.py`, `validation.py`, `feedback.py`) переведён на сервисы: убраны прямые импорты `db`/`pipeline`/`spec_parser`/`excel_builder`/`openpyxl`/`sqlite3`. Добавлены `tests/test_services.py` (27 тестов). 642 passed, ruff clean. |
| 17.12.2026 | Блок B (п.5) | Монолиты разбиты на пакеты с сохранением импортов: `vor/db/` (`core`, `schema`, `specs`, `vors`, `feedback`, `cache`, фасад `Database`/`DDL`) и `vor/spec_parser/` (`parser`, `columns`, `sections`, `items`, `meta`, `excel`, `rooms`, `constants`, фасад с реэкспортом). Поведение не изменилось: 642 passed, ruff clean. |
| 17.12.2026 | Блок C | Прогон реальной СО ВК: 3022 → 1362 WorkItem, 13 warning (0 critical), «Прочее» 0. Все 9 замечаний заказчика закрыты (issues.yaml: closed, verification), VERIFICATION.md актуализирован (10/10 VER pass). Этап 2 — 100% (2.10 закрыт), этап 4 — 50%. 642 passed. |
| 17.12.2026 | Блок D (этап 3) | Реализован SharePoint/Витрокад: `vor/sharepoint/` (`models`, `client` на httpx, `sync`, `__init__`), сервис `vor/services/sharepoint.py`, команда CLI `load`, кнопка «Загрузить из SharePoint» во вкладке «Спецификации». Тесты: `test_sharepoint_client.py` (9), `test_sharepoint_sync.py` (7), +4 CLI, +2 UI. 664 passed, ruff clean. Этап 3 — 90% (ждём креды для живой проверки). |
| 21.12.2026 | Блок D (ОВ1) | Добавлена дисциплина ОВ1 (отопление): справочники `blocks/ОВ1.yaml` (6 блоков, в т.ч. «Отопительные приборы»), `templates/ОВ1.yaml` (6 шаблонов), `validators/ОВ1.yaml` (7 правил); маппинг блока в `grouper._BLOCK_TO_WORK_TYPE` и категория в `spec_parser.constants._CATEGORIES`. Тесты: `test_ov1.py` (10), +3 в `test_references.py`. Ядро не менялось. Этап 5 — 5%. |
| 21.12.2026 | Блок D (ОВ2–ОВ4) | Добавлены дисциплины ОВ2 (вентиляция, 6 блоков/6 шаблонов), ОВ3 (кондиционирование, 7/7), ОВ4 (противодымная вентиляция, 7/7 + «Огнезащита») — справочники `blocks/templates/validators/ОВ2–ОВ4.yaml`; маппинг новых блоков в `grouper` и категорий в `spec_parser.constants`. Тесты: `test_ov234.py` (25 тестов: загрузка справочников, классификация, полный пайплайн на синтетических СО). 702 passed, ruff clean. Этап 5 — 20%. |
| 21.12.2026 | Блок D (АУПС/АУГПТ/ЭМ) | Добавлены дисциплины АУПС (6 блоков/6 шаблонов/5 правил), АУГПТ (8/8/7), ЭМ (6/6/5) — справочники `blocks/templates/validators/АУПС.yaml`, `АУГПТ.yaml`, `ЭМ.yaml`; маппинг блоков в `grouper._BLOCK_TO_WORK_TYPE`, категории и паттерны разделов (`ЭМ/ЭК/ЭГ/ЭО`, `АУПС`, `АУГПТ`) в `spec_parser/constants.py`. Тесты: `test_aups_augpt_em.py` (27 тестов: справочники, классификация, полный пайплайн). 729 passed, ruff clean. Этап 5 — 35%. |
| 21.12.2026 | Блок D (остальные дисциплины) | Добавлены СКС, АК, АСУД, АСУЭ (собственные наборы, блок «Датчики и КИП»), СОУЭ; ЭК/ЭГ/ЭО (← ЭМ), ГПТ (← АУГПТ), ППА (← АУПС), ВК1/ВК2 (← ВК), ТМ (← ОВ1), ХЦ (← ОВ3). `Discipline` enum +6: АСУД, АСУЭ, ВК1, ВК2, ТМ, ХЦ; `grouper` + `Датчики и КИП`; `spec_parser.constants` + разделы `СОУЭ/СКС/АК` и категория «Датчики и КИП». Тесты: `test_other_disciplines.py` (43 теста). 772 passed, ruff clean. Этап 5 — 100% (состав справочников типовой). |
| 21.12.2026 | Блок D (этап 6 LLM) | Реализован этап 6: `llm_client.py` (`OllamaClient` на httpx → `/api/chat`, кэш `llm_cache`, валидация ответа, `LLMError`, few-shot из `issues.yaml`), `hybrid.py` (`HybridGenerator`: шаблон → LLM → fallback), pipeline `_get_generator` поддерживает hybrid + `db_path`, UI-галочка «Использовать LLM (Ollama)», state больше не нормализует hybrid→template. Тесты: `test_llm_client.py` (16), `test_hybrid_generator.py` (7), обновлены UI/state-тесты. 795 passed, ruff clean. Этап 6 — 85% (Ollama ставится на машине пользователя). |
| 29.12.2026 | LLM компании + UI | UI «Спецификации»: выбор дисциплины (`ui.select` «Дисциплина СО», по умолчанию «ВК») для загрузки файла; кнопка «Загрузить из SharePoint» скрыта (`SHAREPOINT_ENABLED=False`), подсказка «СО приходят из Стрим-кад (СОД)». UI «Генерация ВОР»: галочка «Использовать LLM (Ollama)» скрыта — из UI всегда шаблоны. LLM компании: новый `vor/name_generator/company_llm.py` (`CompanyLLMClient`, `CompanyLLMConfig`, OpenAI-совместимый `/chat/completions`, Bearer-ключ, кэш `llm_cache`, ключ не логируется и не хранится на диске); `HybridGenerator` принимает клиент компании; `pipeline._get_generator`/`generate_vor(..., llm_config=...)`; REST `POST /api/v1/generations` — поля `llm_provider`/`llm_base_url`/`llm_model`/`llm_api_key` (только вместе; иначе 400). Тесты: `test_company_llm.py` (9), `test_api_rest.py` (+4), `test_ui.py` (обновлены + дисциплина). 808 passed, ruff clean. |
| 29.12.2026 | Замена ВОР + файл | Повторная генерация той же СО заменяет прежнюю ВОР, не плодя строки: `db.save_vor(..., replace_for_spec=True)` (удаляет прежние `vor_documents` этой СО с позициями, прослеживаемостью и замечаниями в одной транзакции с вставкой), вызывается из `pipeline.generate_vor`. Новый endpoint `GET /api/v1/generations/{vor_id}/file` (токен, fail-closed `401`; `404` — нет ВОР/файла; `400` — путь вне корня проекта) отдаёт xlsx ВОР — СОД сохраняет его документом проекта и индексирует для RAG. Тесты: `test_pipeline.py` (+2: замена той же СО, разные СО не затирают), `test_api_rest.py` (+3: скачивание, 404, путь вне корня). 823 passed, ruff clean. |

---

## 13. Ссылки

- CONTEXT.md — резюме проекта.
- ARCHITECTURE.md — архитектура.
- DATABASE.md — схема БД.
- API.md — интерфейсы.
- RULES.md — правила кода.
- Дорожная карта — стратегия.
- ТЗ — техническое задание.
- HANDOFF.md — эстафета между сессиями.

---

**Конец TASKS.md.**
