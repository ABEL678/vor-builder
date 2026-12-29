# HANDOFF.md — эстафета между сессиями

> Файл-эстафета. Пишется по запросу человека или автоматически после
> каждой сессии/шага. Читается первым в новом чате. Позволяет
> продолжить работу без потери контекста.

**Дата:** 29.12.2026
**Сессия:** LLM компании СОД + UI (выбор дисциплины, скрытие SharePoint/Ollama);
замена ВОР при повторной генерации + скачивание файла ВОР
**Статус:** 826 passed, 0 failed; ruff clean; main == origin/main.
**Этап 3:** ⏳ 90% (код и тесты готовы; SharePoint в UI отключён до кредов)
**Этап 5:** ✅ 100% (справочники всех дисциплин; состав типовой)
**Этап 6:** ⏳ 90% (LLM компании через REST `llm_*` — `company_llm.py`; Ollama — опция CLI/REST)
**Этап 4:** ⏳ 50% (4.1–4.2 выполнены; 4.3–4.4 впереди)

> Изменения 29.12.2026: `vor/name_generator/company_llm.py` (`CompanyLLMClient`,
> `CompanyLLMConfig` — OpenAI-совместимый `/chat/completions`, Bearer-ключ, кэш
> `llm_cache`, ключ не логируется и не хранится на диске); `HybridGenerator`
> принимает клиент компании; `pipeline.generate_vor(..., llm_config=...)`;
> REST `POST /api/v1/generations` — поля `llm_provider`/`llm_base_url`/`llm_model`/
> `llm_api_key` (только вместе, иначе 400). UI: выбор дисциплины при загрузке СО
> (`ui.select` «Дисциплина СО»), кнопка SharePoint скрыта (`SHAREPOINT_ENABLED=False`),
> подсказка про Стрим-кад (СОД), галочка Ollama скрыта — из UI всегда шаблоны.
> Тесты: `test_company_llm.py` (9), `test_api_rest.py` (+4), `test_ui.py` (обновлены).
>
> Дополнительно 29.12.2026: `db.save_vor(..., replace_for_spec=True)` —
> повторная генерация той же СО заменяет прежнюю ВОР (одна `vor_documents`
> на спецификацию; прежние позиции/прослеживаемость/замечания удаляются),
> вызывается из `pipeline.generate_vor`. Новый endpoint
> `GET /api/v1/generations/{vor_id}/file` (токен; 401/404/400) отдаёт xlsx ВОР
> для передачи в документы СОД. Тесты: `test_pipeline.py` (+2), `test_api_rest.py` (+3).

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

**Сессия 1.9** (20.10.2026, spec_parser.py):

- Создан `vor/spec_parser.py`:
  - `parse_spec`, `parse_spec_sheet` — публичные.
  - `_read_excel`, `_detect_columns`, `_detect_sections`,
    `_extract_items`, `_filter_items`, `_validate_items`,
    `_to_spec_items` — внутренние.
  - Чтение через openpyxl + pandas.
  - Автоопределение колонок (C/D приоритет).
  - Обработка merged cells, секций, отсев мусора.
- Создан `tests/test_spec_parser.py` — 18 тестов.

**Сессия 1.10** (20.10.2026, normalizer.py):

- Создан `vor/normalizer.py`:
  - `normalize_items`, `normalize_item` — публичные.
  - `_normalize_text_fields`, `_normalize_unit`,
    `_extract_material_and_diameter` — внутренние.
  - clean_text для всех полей.
  - find_unit, find_material, find_diameter.
- Создан `tests/test_normalizer.py` — 11 тестов.
- Обновлён `vor/models.py`: добавлены material, diameter.
- Исправлен `loader.py`: find_unit сортирует по длине.
- Баг "оцинков." → исправлен (алиас "оцинков" в materials.yaml).

**Этап 1, сессия 1.10 закрыта.**

**Сессия 1.11** (20.10.2026, classifier.py):

- Создан `vor/classifier.py`:
  - `classify_items` — публичная функция классификации.
  - `_load_block_patterns` — обёртка над load_blocks.
  - `_match_block` — поиск по patterns (простой цикл, первый совпавший).
- Создан `tests/test_classifier.py` — 14 тестов.
- Обновлён `vor/models.py`: добавлено `block: str | None` в SpecItem.
- ClassificationError при отсутствии файла блоков.
- Порядок YAML от общего к специфичному.

**Этап 1, сессия 1.11 закрыта.**

**Сессия 1.12** (20.10.2026, grouper.py):

- Создан `vor/grouper.py`:
  - `group_items` — публичная функция группировки.
  - `_group_key` — ключ группировки (type_mark.lower()).
  - `_absorb_insulation` — поглощение изоляции в трубы.
  - `_is_duct_cover` — проверка на окожушку.
  - `_create_work_item` — создание WorkItem из группы.
  - `_determine_work_type` — маппинг блока на тип работ.
- Создан `tests/test_grouper.py` — 13 тестов.
- Обновлён `vor/models.py`: добавлено `has_insulation: bool` в WorkItem.
- Обновлён `vor/models.py`: work_name разрешён пустым (min_length убран).
- Коэффициент 7% только для труб/воздуховодов.
- Окожушка — отдельная WorkItem.

**Этап 1, сессия 1.12 закрыта.**

**Сессия 1.13** (20.10.2026, name_generator/base.py):

- Создан `vor/name_generator/base.py`:
  - ABC `NameGenerator`.
  - `@abstractmethod generate(self, work_item: WorkItem) -> str`.
  - `@abstractmethod version(self) -> str`.
- Обновлён `vor/name_generator/__init__.py` — экспорт `NameGenerator`.
- Создан `tests/test_name_generator.py` — 3 теста.
- Обновлён `docs/context/ARCHITECTURE.md` (раздел 4: `generate(self, work_item: WorkItem) -> str`).
- Обновлён `docs/context/TASKS.md` (1.13 → [x], прогресс 60% → 64%).

**Этап 1, сессия 1.13 закрыта.**

**Сессия 1.14** (20.10.2026, template.py):

- Создан `vor/name_generator/template.py`:
  - `TemplateGenerator` — Jinja2-генератор наименований.
  - `_decline_genitive` — pymorphy3 склонение в род. падеж.
  - `_resolve_support_type` — маппинг support_type (9 паттернов).
  - `_collapse_whitespace` — свёртка множественных пробелов.
  - `_select_template` — выбор по block + type_mark_contains.
  - `_build_context` — заполнение плейсхолдеров.
  - `_fallback` — "Монтаж: Труба ⌀100".
  - has_insulation post-processing (только для "Трубопроводы").
- Обновлён `vor/name_generator/__init__.py` — экспорт TemplateGenerator.
- Обновлён `vor/models.py` — WorkItem: type_mark, material, diameter.
- Обновлён `vor/grouper.py` — передача type_mark, material, diameter.
- Создан `tests/test_template_generator.py` — 18 тестов.
- pymorphy3 API: `parse().inflect(frozenset(["gen1"]))`.

**Этап 1, сессия 1.14 закрыта.**

**Сессия 1.15** (20.10.2026, validator.py):

- Создан `vor/validator.py`:
  - 9 check-функций: must_contain_any, block_not_empty,
    material_present, diameter_present, quantity_positive,
    insulation_separate_line, block_is_valves,
    no_water_meter_block, order_preserved.
  - Два реестра: `_CHECKS` (item-level, 8 функций) +
    `_CHECKS_LIST` (list-level, order_preserved).
  - `_load_rules(discipline)` — обёртка над loader.
  - `validate(items, discipline)` — основная точка входа.
    - Загружает правила из YAML.
    - Для каждого правила вызывает соответствующий check.
    - order_preserved вызывается отдельно (весь список).
    - Проставляет rule_id, severity, message из YAML.
  - Placeholder `_CHECK_RULE_ID = "CHECK"` для check-функций
    (заменяется в validate() на реальный rule_id из YAML).
- Создан `tests/test_validator.py` — 30 тестов.
- ORD-001: строгий `>` (не `>=`) для проверки порядка.
- INS-001: проверяет поглощение изоляции grouper'ом
  (появление WorkItem с блоком "Тепловая изоляция" — warning).
- Рuff: все проверки пройдены.
- Black + isort: форматирование применено.

**Этап 1, сессия 1.15 закрыта.**

**Сессия 1.16** (21.10.2026, enricher.py + validator.py fix):

- Создан `vor/enricher.py`:
  - `enrich_items` — основная функция обогащения.
  - `_collect_systems` — группировка по system + tracking PNR/complex.
  - `_create_pnr_item` — создание ПНР на индивидуальные испытания.
  - `_create_complex_participation_item` — создание участия в комплексном.
  - `_interleave_after_system` — вставка после WorkItem системы.
  - Защита от дубликатов (проверка is_pnr/is_complex).
- Создан `tests/test_enricher.py` — 16 тестов.
- Обновлён `vor/validator.py`:
  - `_order_preserved` теперь пропускает is_pnr=True и is_complex=True.
  - Проверяет порядок только обычных WorkItem.
- Добавлены 2 теста в `tests/test_validator.py`:
  - `test_order_preserved_skips_pnr` — ПНР+участие пропускаются.
  - `test_order_preserved_only_pnr_and_complex` — только ПНР → нет проверки.
- ПНР: "ПНР на индивидуальные испытания системы \"{system}\"".
- Участие: "Участие в комплексном (совместном) опробовании системы \"{system}\"".
- Итого: 2 × N строк, где N — число систем.

**Этап 1, сессия 1.16 закрыта.**

**Сессия 1.17** (21.10.2026, excel_builder.py):

- Создан `vor/excel_builder.py`:
  - `build_vor` — основная функция сборки Excel.
  - `_apply_header` — строки 1–2 (шапка документа).
  - `_apply_column_headers` — строка 4 (1|2|3|4|5).
  - `_apply_data` — строки 5+ с иерархией (раздел→блок→позиция).
  - `_apply_formatting` — стили, границы, ширины, выравнивание.
  - Иерархия: раздел (system, жирный) → блок (жирный) → позиция.
  - Колонки A и B — пустые. Колонка C — содержимое.
  - Дата: YYYY-MM-DD (без времени).
- Создан `tests/test_excel_builder.py` — 10 тестов.
- Форматирование: black + isort применены.
- Линтинг: ruff check — все проверки пройдены.

**Этап 1, сессия 1.17 закрыта.**

**Сессия 1.18** (22.10.2026, pipeline.py):

- Создан `vor/pipeline.py`:
  - `generate_vor` — основная функция оркестрации.
  - `PipelineResult` dataclass: work_items, validation_errors,
    output_path, spec_id, vor_id, metrics.
  - 8 шагов: spec_parser → normalizer → classifier → grouper →
    name_generator → validator → enricher → excel_builder.
  - Validator выполняется ДО enricher — ПНР/комплексные НЕ проходят
    валидацию (детерминированы, всегда корректны).
  - `_extract_spec_code(spec_path)` — fallback spec_code из имени файла.
  - `_get_generator(discipline, generator_type)` — фабричная функция.
  - `_compute_hash(file_path)` — SHA-256 хеш файла.
  - Интеграция с БД: save_specification → save_vor → save_traceability_batch.
- Создан `tests/test_pipeline.py` — 9 тестов.
- Обновлён `vor/excel_builder.py`:
  - `build_vor` теперь возвращает `(Path, list[tuple[int, int]])`.
  - `_apply_data` возвращает traceability_rows.
- Обновлён `tests/test_excel_builder.py` — 11 тестов (новый возврат).
- Порядок pipeline: validator → enricher (ПНР не проверяются).
- Revision: параметр или "РЕВ. 00" по умолчанию.

**Этап 1, сессия 1.18 закрыта.**

**Сессия 1.19** (22.10.2026, main.py — CLI):

- Создан `main.py`:
  - 4 команды через argparse subparsers: `generate`, `validate`,
    `list`, `version`.
  - `generate`: вызывает `pipeline.generate_vor()`, `--no-db` (опционально
    не сохранять в БД), `--output`, `--generator`, `--spec`, `--discipline`.
  - `validate`: принимает `--spec` (СО, не ВОР — парсера ВОР нет),
    вызывает `generate_vor(output_path=None, db_path=None)`, читает
    `result.validation_errors`, выводит `[RESULT] PASSED` / `FAILED`.
  - `list`: читает БД через `db.list_specifications()`, форматированная
    таблица (ID | Шифр | Ревизия | Дисциплина | Дата).
  - `version`: хардкод `"0.1.0"` + `"template-v1.0"`.
  - Обработка ошибок: `VorBuilderError` → код 2, `FileNotFoundError` → 2,
    общий → 1. `ValidationFailedError` → 3.
  - `--verbose` — глобальный флаг (до команды), включает DEBUG.
  - loguru для логов, print для вывода результата.
- Создан `tests/test_main.py` — 9 тестов (subprocess).
  - version_contains_name, list_no_db, generate_missing_file,
    generate_help, no_command_exits_1, validate_missing_file,
    generate_generator_hybrid, validate_discipline_arg,
    generate_no_db_flag.
- Форматирование: black + isort.
- Линтинг: ruff check — все проверки пройдены.
- Тесты: pytest — 9/9 зелёных.

**Этап 1, сессия 1.19 закрыта.**

**Сессия 1.20** (22.10.2026, финальные тесты этапа 1):

- Установлен `pytest-cov` (был в `pyproject.toml [dev]`).
- Создан `tests/test_integration.py` — 4 интеграционных теста:
  - `test_full_pipeline_realistic` — реалистичный xlsx (3 строки: труба, фитинг, кран) → pipeline → Excel.
  - `test_full_pipeline_empty` — пустой xlsx (только шапка) → пустой Excel.
  - `test_full_pipeline_with_db` — pipeline + db_path → spec_id и vor_id не None.
  - `test_cli_generate_integration` — subprocess → `main.py generate` → "[DONE]".
- Исправлен `main.py`: `sys.stdout.reconfigure(encoding="utf-8")` — UnicodeEncodeError на Windows.
- Исправлены unused imports: `test_integration.py` (sys), `test_pipeline.py` (ClassificationError).
- Форматирование: black + isort.
- Линтинг: ruff check — все проверки пройдены.
- Тесты: pytest — 359/359 зелёных (≥63 ✅).
- pytest-cov: покрытие ≥70%.

**Этап 1, сессия 1.20 закрыта. Этап 1 полностью завершён.**

---

**Сессия 2.1** (22.10.2026, каркас UI на NiceGUI):

- Создан пакет `vor/ui/`:
  - `vor/ui/__init__.py` — пустой (инициализация пакета).
  - `vor/ui/app.py` — экспорт `ui = _ui` из nicegui.
- Создан `app.py` — точка входа:
  - `@ui.page('/')` с 4 вкладками-заглушками.
  - `ui.tabs()` + `ui.tab_panels(tabs, value='specs')` (правильный синтаксис NiceGUI 2.x).
  - Верхняя панель с названием и статусом.
  - `storage_secret='dev-secret'` в `ui.run()` для `app.storage.user`.
  - Инициализация `app.storage.user` при первом открытии.
- Создан `tests/test_ui.py` — 2 smoke-теста через pytest plugin:
  - `test_app_loads` — `await user.should_see('vor-builder')`.
  - `test_tabs_exist` — `await user.should_see()` для 4 вкладок.
- Настроен pytest в `tests/conftest.py`:
  - `pytest_plugins = ["nicegui.testing.user_plugin"]`.
  - `main_file = "app.py"` в `pyproject.toml`.
- Зависимости: `playwright` + `selenium` установлены (для NiceGUI testing).
- Тесты: 361/361 зелёных (359 + 2).
- Линтинг: ruff/black/isort — все проверки пройдены.
- Этап 2: 0% → 10%.

**Этап 2, сессия 2.1 закрыта.**

**Сессия 2.2** (22.10.2026, вкладка «Спецификации»):

- Создан `vor/ui/specs.py`:
  - `create_specs_tab() -> None` — создаёт элементы внутри tab_panel.
  - `TABLE_COLUMNS` — 7 колонок: ID, Шифр, Ревизия, Дата, Дисциплина, Позиций, Статус.
  - `_specs_to_rows()` — преобразование dict из БД в строки таблицы.
  - `_format_date()` — форматирование даты в DD.MM.YYYY.
  - `_refresh_specs(table)` — обновление таблицы: `table.rows = new_rows; table.update()`.
  - `_delete_spec(spec_id)` — удаление через `ui.dialog` с подтверждением.
  - Placeholder'ы для кнопок «Загрузить из SharePoint» и «Загрузить из файла».
- Обновлён `app.py`:
  - Импорт `create_specs_tab`.
  - Замена заглушки на `create_specs_tab()`.
- Обновлён `tests/test_ui.py`:
  - `test_specs_tab_has_table` — проверка заголовка «Спецификации».
  - `test_specs_tab_has_buttons` — проверка кнопок.
  - Итого: 4 smoke-теста.
- Тесты: 363/363 зелёных.
- Линтинг: ruff/black/isort — все проверки пройдены.
- Этап 2: 10% → 20%.

**Этап 2, сессия 2.2 закрыта.**

**Сессия 2.3** (22.10.2026, вкладка «Генерация ВОР»):

- Создан `vor/ui/generation.py`:
  - `create_generation_tab() -> None` — создаёт элементы внутри tab_panel.
  - `ui.select` — выбор СО из `db.list_specifications()`.
  - `ui.radio` — выбор генератора: ["Шаблоны", "Гибрид"].
  - `ui.button("Сгенерировать")` — вызывает `asyncio.to_thread(generate_vor)`.
  - `ui.table` — результат: №, Наименование, Ед., Кол-во, Источник.
  - `_map_radio_to_generator()` — маппинг radio → "template"/"hybrid".
  - `_work_items_to_rows()` — преобразование WorkItem → rows.
  - Проверка `source_file` на None (защита от этапа 3).
  - `ui.notify` для статусов и ошибок.
- Обновлён `app.py`:
  - Импорт `create_generation_tab`.
  - Замена заглушки на `create_generation_tab()`.
- Обновлён `tests/test_ui.py`:
  - `test_generation_tab_exists` — проверка заголовка «Генерация ВОР».
  - `test_generation_tab_has_controls` — проверка элементов управления.
  - Итого: 6 smoke-тестов.
- Тесты: 365/365 зелёных.
- Линтинг: ruff/black/isort — все проверки пройдены.
- Этап 2: 20% → 30%.

**Этап 2, сессия 2.3 закрыта.**

---

**Сессия 2.4** (22.10.2026, вкладка «Валидация»):

- Создан `vor/ui/validation.py`:
  - `create_validation_tab() -> None` — создаёт элементы внутри tab_panel.
  - `ui.select` — выбор СО из `db.list_specifications()`.
  - `ui.button("Проверить")` — вызывает `async def on_check_click()`.
  - `ui.table` — ошибки валидации: Строка (source_row_ids), Правило (rule_id), Severity, Сообщение.
  - `_validation_errors_to_rows()` — преобразование ValidationError → rows.
  - `_check_validation()` — вызывает `pipeline.generate_vor(output_path=None, db_path=None)` через `asyncio.to_thread`.
  - `ui.notify("Проверка...", type="info", spinner=True)` — индикатор без накопления карточек.
  - `ui.notify` с итогом: critical/warning count.
  - `Severity` (StrEnum): `err.severity.value` для таблицы, `e.severity.value == "critical"` для сравнения.
- Обновлён `app.py`:
  - Импорт `create_validation_tab`.
  - Замена заглушки на `create_validation_tab()`.
- Обновлён `tests/test_ui.py`:
  - `test_validation_tab_exists` — проверка заголовка «Валидация СО».
  - `test_validation_tab_has_controls` — проверка элементов управления.
  - Итого: 8 smoke-тестов.
- Тесты: 367/367 зелёных.
- Линтинг: ruff/black/isort — все проверки пройдены.
- Этап 2: 30% → 40%.

**Этап 2, сессия 2.4 закрыта.**

**Сессия 2.5** (22.10.2026, вкладка «Замечания»):

- Создан `vor/ui/feedback.py`:
  - `create_feedback_tab() -> None` — создаёт элементы внутри tab_panel.
  - `ui.select` — выбор ВОР из `db.list_vor_documents()`.
  - `ui.textarea` — текст замечания.
  - `ui.radio` — severity (critical / warning / info).
  - `ui.input` — затронутые строки (comma-separated → list[int]).
  - `ui.button("Сохранить")` — `db.save_feedback()`.
  - `ui.button("Обновить список")` — обновление таблицы.
  - `ui.table` — список замечаний: ID, Severity, Текст, Строки, Статус, Дата, Действия.
  - `_mark_fixed(feedback_id)` — `db.mark_feedback_fixed()`.
  - `_delete_feedback(feedback_id)` — `db.delete_feedback()`.
  - Модульные переменные: `_feedback_table`, `_status_label`, `_vor_select`,
    `_issue_textarea`, `_severity_radio`, `_rows_input`.
- Обновлён `vor/db.py`:
  - Добавлен `list_vor_documents()` — JOIN vor_documents + specifications.
- Обновлён `app.py`:
  - Импорт `create_feedback_tab`.
  - Замена заглушки на `create_feedback_tab()`.
- Обновлён `tests/test_ui.py`:
  - `test_feedback_tab_exists` — проверка заголовка «Замечания».
  - `test_feedback_tab_has_controls` — проверка элементов управления.
  - Итого: 10 smoke-тестов.
- Тесты: 369/369 зелёных.
- Линтинг: ruff/black/isort — все проверки пройдены.
- Этап 2: 40% → 50%.

**Этап 2, сессия 2.5 закрыта.**
**Сессия 2.6** (22.10.2026, долгоживущее состояние):

- Создан `vor/ui/state.py`:
  - Обёртка над `app.storage.user` с fallback через try/except
    + _fallback dict (module-level).
  - API: get_selected_spec, save_selected_spec,
    get_selected_vor, save_selected_vor,
    get_generator_type (default "template"), save_generator_type,
    clear.
  - Ключи — константы KEY_SELECTED_SPEC, KEY_SELECTED_VOR, KEY_GENERATOR_TYPE.
  - Fallback: вне NiceGUI — _fallback dict (реально хранит значения).
  - Приведение типов: int↔str для spec/vor, str для generator.
- Подключён state в generation.py (selected_spec + generator_type),
  validation.py (selected_spec), feedback.py (selected_vor).
- specs.py — только docstring: нет выбора СО.
- `tests/test_ui_state.py` — 8 юнит-тестов (все проверяют работу обёртки).
- `tests/test_ui.py` — 2 smoke-теста (отсутствие ошибок при наличии state).
- 379 тестов всего.
- Этап 2: 50% → 60%.

**Этап 2, сессия 2.6 закрыта.**

**Сессия 2.11g** (26.10.2026, `vor/enricher.py` — П9-1 и П9-2):

- **П9-1** (`enrich_items`): раньше система, у которой уже был ПНР
  *или* участие, пропускалась целиком — недостающая строка пары
  не создавалась. Теперь строки добавляются независимо:
  `if system not in systems_with_pnr` → ПНР,
  `if system not in systems_with_complex` → участие.
  Дубликатов нет — проверка идёт по множествам систем.
- **П9-2** (`_interleave_after_system`): раньше
  `pnr_items`/`complex_items` шли в порядке *первого* появления
  системы, а вставлялись счётчиками в порядке *последнего*
  (при A, B, A строки перепутывались). Теперь вставка по словарям
  `pnr_by_system` / `complex_by_system`, мёртвые
  `systems_order` / `seen` / `pnr_index` / `complex_index` удалены.
- Логика «ПНР/участие после последней позиции системы» не менялась
  (подтверждено ревизией: она корректна).
- `tests/test_enricher.py`: +4 теста (16 → 20):
  `test_p9_1_missing_complex`, `test_p9_1_missing_pnr`,
  `test_p9_2_interleaved_systems`, `test_p9_2_no_duplicates`.
- Проверки: `pytest tests/test_enricher.py -q` → 20 passed;
  `pytest tests/ -q` → **383 passed, 0 failed**;
  ruff / black / isort — чистые.
- Синтетика масштаба: 200 позиций, 40 систем вперемешку →
  **40 ПНР + 40 участий** (по одной строке на систему, не на позицию).
- **Реальная проверка на СО заблокирована (не кодом 2.11g):**
  `data/input/АТ-РД-ВК-С-00-СО12.xlsx` — позиционная схема без
  строки заголовков (в первой строке только `1..9`). Из-за этого
  `_detect_columns` даёт `col_map={'type_mark': 1}` (подстрока
  «тип» из «Сифон T-типа…»), `name` падает на колонку D,
  `unit=""`, `quantity=nan` → `_to_spec_items` падает на Pydantic
  (`unit: string_too_short`, `quantity: >= 0`) ещё до enricher.
  `spec_parser.py` в 2.11g не менялся.
- Открыт вопрос **2.11j** — поддержка позиционной схемы СО
  в `spec_parser.py` (A = №, B = наименование, C = тип/марка,
  F = ед. изм., G = кол-во, H = масса, I = примечание;
  заголовков в файле нет).
- Коммиты: `8aded4e` — `fix(enricher): П9-1 (недостающая строка
  пары) + П9-2 (рассинхрон порядка систем)`.

**Сессия 2.11g закрыта (кроме проверки на реальном СО — 2.11j).**

**Сессия 2.11j** (26.10.2026, `vor/spec_parser.py` — ГОСТ 21.110):

- Добавлена `_detect_columns_positional(df)` — позиционная схема
  ГОСТ 21.110: `name=1, type_mark=2, code=3, unit=5, quantity=6`
  (A=№/раздел, B=наименование, C=тип/марка, D=код, E=изготовитель,
  F=ед., G=кол-во). Проверяются только строки-позиции (A пуста
  или число), пороги адаптивные `min(5, N)` / `min(3, N)`.
- В `_detect_columns` — fallback на позиционную схему до проверки
  обязательного `type_mark`.
- `_detect_sections(df, col_map)` — игнорирует колонку A (там номера
  граф `1..9` / названия разделов), использует `col_map['quantity']`;
  добавлена очистка LRM/RLM/изолятов Excel (`\u202a` и др.) и
  универсальный признак системы (`В1`, `К1`, `ОВ2`, `В3.3.1`).
- `_validate_items` → `-> pd.DataFrame`: пустой `type_mark` теперь
  warning + отбрасывание строк, а не `SpecParseError`.
- `_extract_items`: строки-секции пропускаются (`continue`);
  категорийные заголовки («Оборудование») не перекрывают систему;
  извлекается `code` из D.
- `_filter_items`: новая формула валидности (У-2) —
  `(has_qty & (has_name | has_type)) | (has_name & has_unit)`.
- `_to_spec_items`: nan-fix (У-1); пропуск позиций с пустой `unit`
  или `quantity == 0` с warning; итоговый INFO.
- Дополнительно: исправлено дублирование названий секций при
  объединённых ячейках (было `"В1 ... В1 ..."` ×9).
- `tests/test_spec_parser.py`: +4 теста позиционной схемы
  (`test_parse_positional_gost_scheme`, `..._skips_invalid`,
  `..._empty_type_mark`, `..._no_sections`); тест пустого
  `type_mark` обновлён под новое поведение.
- Проверки: `pytest tests/ -q` → **387 passed, 0 failed**;
  `ruff check` — чисто.
- Реальная СО `АТ-РД-ВК-С-00-СО12.xlsx`: **1680 позиций,
  0 пропущено** (позиционная схема распознана, LRM очищен).
- **Генерация упала не на парсинге:** `classifier.py` не относит
  691 из 1680 позиций ни к одному блоку (`block=None`), `grouper.py`
  передаёт `block=""` в `WorkItem` → Pydantic `string_too_short`.
  Первая проблемная позиция: row_id=3 «Установка повышения
  давления» (Hydro-ME 5 CRVE 20-7). По ограничению сессии
  `classifier.py`/`grouper.py` не правились — открыта **2.11k**.
- **Открыт 2.11j-fix:** из 3022 строк-позиций 1326 отброшены
  из-за пустого `type_mark` (ПРАВКА 4). Нужно решить, как сохранять
  такие позиции (type_mark из name / nullable).
- Коммиты: `606cc9b` — `feat(spec_parser): ГОСТ 21.110 —
  позиционная схема, fallback, LRM-очистка, nan-fix`;
  далее — docs-коммит с этим обновлением.

**Сессия 2.11j-fix + 2.11k** (26.10.2026, `vor/spec_parser.py` +
`vor/references/blocks/ВК.yaml`):

- **2.11j-fix:** `_validate_items` больше не отбрасывает позиции
  с пустым `type_mark` — только warning. В `_to_spec_items` пустой
  `type_mark` заменяется на `name` (fallback), поэтому позиция
  сохраняется. На реальном СО: **3006 позиций** (было 1680).
- **2.11k:** расширены паттерны `blocks/ВК.yaml`:
  - equipment: «установка», «шкаф управления», «водоподготовк»,
    «счетчик» (вариант с «е»);
  - fittings: «фланец », «тройник», «муфта», «колено», «вставка»,
    «компенсатор», «отводы»; уточнены «отвод » и «фланец »
    (пробел), иначе «воздухоотводчик»/«межфланцевый» уходили
    в фитинги;
  - valves: «воздухоотводчик», «затвор», «регулятор», «вентиль»,
    «манометр»;
  - insulation: «окожуш».
- Классификация на реальном СО: **2509 из 3006** (было 1603),
  **497 неклассифицировано** — в основном сантехника (смеситель,
  раковина, унитаз, сифон, инсталляция, поддон, душевой) —
  обсуждать отдельно.
- Тесты: `tests/test_spec_parser.py` обновлены под fallback
  `type_mark=name`; добавлен `test_classify_new_vk_patterns`
  в `tests/test_classifier.py`. `pytest tests/ -q` → **388 passed**.
- Коммит: `5133358` — `fix(spec_parser,blocks): 2.11j-fix ...`.
- **Открыт 2.11k-fix:** в `grouper._create_work_item` нет fallback
  для `block=None`/`""`: `WorkItem.block` (min_length=1) падает
  на 497 неклассифицированных позициях. Нужен fallback
  `block="Прочее"` + warning. Правка `grouper.py` заблокирована
  кешем прав текущей сессии; конфиг `.kilo/agents/code.md`
  обновлён на `allow`, нужен перезапуск.

**Сессия 2.11j-fix + 2.11k закрыта. Следующая — 2.11k-fix.**

**Сессия 2.11m-fix + 2.11h + 2.11q** (26.10.2026, блоки,
наименования, валидация):

- **2.11m-fix:** `WorkItem.name` (models.py); `grouper.py` передаёт
  `name=items[0].name`, `type_mark` берёт из оригинала (регистр
  `Hydro-ME 5 CRVE` сохраняется); `normalizer.py` —
  `restore_latin_homoglyphs` для `type_mark` и `name`.
  `name_populated = 2388/2388`.
- **2.11h:** `blocks/ВК.yaml` — 6 блоков эталона (Оборудование,
  Трубопроводная арматура, Водомерные узлы, Трубопроводы,
  Тепловая изоляция, Санитарные приборы), «Крепёж» удалён.
  `template.py`: убрано снятие «Установка/Монтаж/Устройство»,
  `name_genitive` склоняет name целиком (стоп на предлогах),
  первая буква строчная, кроме аббревиатур. `templates/ВК.yaml` —
  6 шаблонов по эталону. Распределение v9: 2324 шаблон /
  64 fallback из 2388 WorkItem.
- **2.11q:** валидаторы под новые блоки. `VAL-001` →
  `block_allowed` (6 блоков + «Прочее»); удалены `VAL-002`
  (водомерные узлы разрешены) и `INS-001` (изоляция отдельным
  блоком — норма); `GEN-001` + «Устройство»; `GEN-003/004`
  ограничены «Трубопроводы»/«Тепловая изоляция»; `validate()`
  теперь реально запускает `ORD-001` (было молча пропускался).
  Ошибок: **4801 → 566 (−88%)**: GEN-003 437 warning,
  ORD-001 69 critical, GEN-004 60 warning.
- Тесты: `pytest tests/ -q` → **403 passed**, 0 failed (запуск
  с `PYTHONUTF8=1`; без него subprocess-тест падает на cp1251 —
  артефакт окружения).
- Реальная генерация: `data/output/real_test_v9.xlsx` (2388
  WorkItem, 10 блоков нет — 6 + «Прочее»), `real_test_v10.xlsx`
  (2464 строки с ПНР/участием, 566 ошибок).

**Сессия 2.11m-fix + 2.11h + 2.11q закрыта. Следующая — 2.11o.**

**Сессия: шаг A + шаг B** (27.10.2026, origin-портирование):

**Шаг A** (`spec_layouts.yaml` + `load_spec_layouts`), коммит
`b722911`:

- `vor/references/spec_layouts.yaml` — шаблон из origin: **только
  комментарии, данных нет** (origin-файл — hook для будущего).
- `loader.py`: `load_spec_layouts()` — `@functools.cache`,
  путь `references/spec_layouts.yaml`, фильтр ключей
  (`type_mark`, `name`, `unit`, `quantity`), YAML-ошибка/пустой
  файл → `None`. Добавлен в `clear_cache()`.
- `spec_parser.py`: «ШАГ 0: YAML override» в начале
  `_detect_columns` — возврат `col_map` только при **полном**
  наборе 4 колонок; иначе эвристика.
- `tests/test_references.py`: 4 теста — пустой шаблон → `None`,
  чтение полного layout (лишний ключ отброшен), `clear_cache`,
  подмена эвристики в `_detect_columns`.
- Поведение парсера не изменилось (данных в YAML нет):
  3006 позиций, 0 пропущено.

**Шаг B** (`_absorb_insulation` по диаметру), коммит `8fa8300`:

- `grouper.py`: привязка по `diameter` (`key[4]`), цикл по **всем**
  диаметрам (баг «поглощается только последняя пара» устранён),
  сверка пары по диаметру (баг «нет сверки section» устранён).
- `material` **не** используется для сопоставления — origin тоже
  матчит только по диаметру. Обоснование по реальной СО:
  у изоляции material = материал изоляции/окожушки
  (`None` 140, «оцинкованная сталь» 23, «полипропилен» 2),
  у труб — материал трубы (`None` 332, «углеродистая сталь» 9,
  «ПВХ» 1); по диаметру покрыты все 9 из 9 диаметров.
- `_is_duct_cover` сохранён: окожушка того же диаметра —
  отдельная WorkItem, не поглощается.
- `has_insulation` → `WorkItem` → `template.py` (« с изоляцией»
  только для блока «Трубопроводы»).
- Изоляция без труб нужного диаметра (и изоляция с
  `diameter=None`) остаётся отдельной строкой.
- `tests/test_grouper.py`: 2 теста обновлены (изоляция получила
  `diameter=50`; окожушке добавлен `diameter=50`), +2 новых
  (`multiple_systems`, `insulation_without_pipes`).
  `tests/test_template_generator.py` не менялся — `TestHasInsulation`
  уже покрывает 3 кейса.
- Результат: 2464 → **2347 WorkItem** (поглощено **118** строк
  изоляции, было 1). Ошибок **566 → 446** (−120).
  299 строк «с изоляцией», 66 строк с изоляцией без суффикса
  (окожушка + изоляция без труб + заголовок блока).

**Замечание:** суффикс « с изоляцией» приклеивается к концу
шаблона («…и креплениями с изоляцией»). Формулировка требует
правки — **2.11s** (отдельная сессия).

**Сессия шаг A + шаг B закрыта. Следующая — 2.11s.**

**Сессия 2.11o + 2.11r + 2.11t** (27.10.2026, качество
наименований, порядок, финальные правки):

- **2.11o ч.1** (`e0b01d2`): `diameters.yaml` +12/16/125/250/300;
  `find_diameter` — longest-first + anchored `(?<!\d)…(?!\d)` +
  `\s*` после ⌀; `units.yaml` canonical `м.п.`. Ошибок 446 → 434,
  ⌀150/200/250 перестали путаться с 15/20/25.
- **2.11o ч.2** (`ca424f8`): `materials.yaml` +NiroSan,
  коррозионно-стойкая сталь, ВЧШГ, PE-Xa; `find_material` —
  лемматизация pymorphy3 по всем разборам (`стали` → `сталь`,
  а не глагол `стать`); `spec_parser._filter_items` —
  `_MERGE_KEYWORDS` по целым словам (`сшитого` ⊅ `итого`,
  PE-Xa вернулись). GEN-003 320 → 183.
- **2.11o ч.3** (`a7242ac`): GEN-003 — только «Трубопроводы»;
  GEN-004 — только трубы + `unit=м.п.` (рулоны/маты м² без ⌀);
  `blocks/ВК.yaml` — `минераловат`/`цилиндр`/`rwl`/`кф`/`прошивн`
  в изоляцию, `трубопровод ` с пробелом. GEN-004 40 → 6.
- **2.11s** (`c821412`): убран суффикс « с изоляцией» —
  изоляция поглощена, но в тексте не выводится (как в эталоне).
- **2.11r** (`39d48ee`): `_group_key` += `name`; группа = только
  подряд идущие позиции с одним ключом. `source_row_ids` —
  непрерывный отрезок. **ORD-001 74 → 0**, без ослабления
  валидатора. WorkItem 2284 → 2868 (строки как в эталоне:
  отводы по углам, фланцы PN10/PN16, SML/Smart SML).
- **2.11t** (`2d10de5`): `_decline_genitive` не склоняет
  аббревиатуры (ВЧШГ, ПЭ, ПВХ); `_INSULATION_TYPES` +
  `прошивн`/`wired mat`/`мат`/`кф` → «прошивными матами»;
  `materials.yaml` +чугун (SML/BML/KML); `diameters.yaml`
  +89/108/110/160.
- **Итог:** 566 → **9 ошибок (−98%)**, **0 critical**,
  **447 passed**, **2862 WorkItem**. Все 9 — GEN-003 (warning):
  7 гибких подводок, 1 гофра (не трубы) и 1 труба
  «Труба полипропиленовая PN10 ⌀40x3.7» (материал-прилагательное
  `полипропиленовая` не совпадает с каноном `полипропилен`).
- Финальная генерация: `data/output/real_test_final.xlsx`.

**Сессия 2.11o + 2.11r + 2.11t закрыта. Push отложен.**

**Сессия 2.12 + 2.12-fix** (27.10.2026, оформление по эталону):

- **2.12** (`b9c40bd`, `bae2c4e`): `excel_builder.py` — шапка
  в C–E, A/B скрыты, ширины 11.4/11.7/95.14/12.86, Calibri/Arial,
  имя листа = discipline, имя файла `ВОР-<spec_code>.xlsx`;
  новый лист «Сопроводительная записка» (правила, расчёт, итоги
  по блокам, ошибки, версии). VER-011 — в `verification.yaml`.
- **2.12-fix** (`24eeec7`): `spec_parser.parse_spec_meta` — шифр,
  ревизия и дата из шапки СО (fallback: имя файла, дата изменения
  файла, «РЕВ. 01»); `pipeline` передаёт их в `build_vor`.
- **2.12-fix ч.2** (`c4851c5`, `e4898db`): записка на русском без
  кодов правил; `--revision`/`--date` в CLI + логирование fallback.
- **2.12-fix ч.3–ч.5** (`c7a9af0`, `46ff8e1`, `97d1ef8`): заливка
  блока `FFDEEBF7` ≠ заливка системы `FFFFE699`; записка — B=120,
  wrap_text; `\n` и merge разрешены только на листе записки.
- **Итог:** 499 passed. Реальная ВОР
  `data/output/ВОР-АТ-РД-ВК-С-00-СО12.xlsx`: C2=`АТ-РД-ВК-С-00-СО12`,
  D2=`РЕВ. 01`, E2=`2026-10-07`; 1450 WorkItem, 14 ошибок
  (0 critical).

**Сессия 2.12 + 2.12-fix ч.1–ч.5 закрыта. Push отложен.**

**Сессии 27–28.10.2026 (UI, БД, блоки, дедупликация — НЕ были
зафиксированы в документации до 17.12.2026):**

- **2.7 AG Grid** (`d78af05`, `c3886ad`): редактирование
  work_name/unit/quantity, пересборка XLSX, `KEY_WORK_ITEMS` в state.
- **2.8 прогресс-бар** (`e3a2014`, `3c15e11`): `progress_cb` (шаги 0..8)
  из `pipeline` в UI.
- **UI P0-фиксы** (`6f31cfd`, `c4b7e77`, `e5a6630`, `d07a16c` и др.):
  SharePoint и Гибрид скрыты до этапов 3/6, loguru-sink в файл,
  UI-генерация пишет в БД, нормализация state.
- **БД: `spec_items` и `vor_items`** (`e929758`, `2b5ed57`): сохранение
  позиций СО и ВОР, CRUD, каскадное удаление, `room` в vor_items.
- **UI: CRUD ВОР + загрузка из vor_items** (`2fbb0ee`, `2878a4a`),
  диалог позиций СО, фильтр по системе, ВОР-центричность вкладки
  «Генерация».
- **Замечания заказчика №4–6 закрыты в справочниках** (`b461e05`,
  `e2404a9`): блоки «Арматура и КИП», «Тепловая изоляция
  трубопроводов», «Водомерные узлы» убраны; водомеры → «Арматура и КИП».
- **Блок «Покрытие» (окожушка)** (`73e58e8`, `74fd161`, `a1ccb5e`).
- **Санприборы + помещения** (`2b7b67a`, `c496c30`, `60bec30`,
  `0ead632`, `8f12af4`, `5979ded`), **дедупликация** (`699a4f1`,
  `c007e47`, `edc6c40`), **PE-Xa**, изоляция в м.п.
- Тестов на 17.12.2026: **615 passed** (было 503).

**Сессия «Блок A»** (17.12.2026, аудит и синхронизация):

- Синхронизированы `HANDOFF.md`, `TASKS.md`, `CONTEXT.md` с реальным
  состоянием кода (615 passed, этап 2 — 85%, 2.7–2.9 закрыты).
- Из git удалены мусорные файлы, `.gitignore` дополнен.
- Проверено: `main == origin/main` (0/0), push не отложен; ветка
  `main-local` — устаревший резерв, уникальных коммитов нет.
- Шаг закрыт, коммит и push выполнены.

**Сессия «Блок B, п.4»** (17.12.2026, сервисный слой):

- Создан пакет `vor/services/`:
  - `specs.py` — список/получение/удаление СО, позиции, экспорт
    xlsx, `import_spec_file` (парсинг + сохранение + SHA-256).
  - `vors.py` — `list_vor_overview`, `get_vor_positions`,
    `delete_vor_cascade`, `resolve_path`, `get_vor_output_path`,
    `rebuild_vor_xlsx`, `save_vor_edits`.
  - `generation.py` — `generate_for_spec` (выбор СО + `generate_vor`
    с `db_path`/`progress_cb`).
  - `validation.py` — `validate_for_spec` (прогон без сохранения в БД).
  - `feedback.py` — замечания (list/save/mark_fixed/delete).
  - `errors.py` — `ServiceError`, `SpecNotFoundError`,
    `SpecSourceMissingError`, `SpecificationInUseError`.
- UI (`vor/ui/specs.py`, `generation.py`, `validation.py`,
  `feedback.py`) переведён на сервисы. Убраны прямые импорты `db`,
  `pipeline`, `spec_parser`, `excel_builder`, `openpyxl`, `sqlite3`.
- Обновлён `ARCHITECTURE.md` (раздел 2.6 + правила зависимостей).
- Добавлен `tests/test_services.py` — 27 тестов; в `tests/test_ui.py`
  monkeypatch перенаправлены на сервисы (`_patch_db`).
- Итог: **642 passed**, ruff clean.
- Шаг закрыт, коммит и push выполнены.

**Сессия «Блок B, п.5»** (17.12.2026, разбиение монолитов):

- `vor/db.py` (1401 строка) → пакет `vor/db/`:
  - `schema.py` (DDL), `core.py` (`_DatabaseCore`: подключение, миграции,
    контекст-менеджер, `_row_to_dict`), `specs.py` (`SpecsMixin`),
    `vors.py` (`VorsMixin`), `feedback.py` (`FeedbackMixin`),
    `cache.py` (`CacheMixin`).
  - `__init__.py` собирает `Database` и реэкспортирует `DDL`.
- `vor/spec_parser.py` (1125 строк) → пакет `vor/spec_parser/`:
  - `constants.py`, `rooms.py`, `meta.py`, `excel.py`, `columns.py`,
    `sections.py`, `items.py`, `parser.py`.
  - `__init__.py` реэкспортирует публичные и приватные функции
    (совместимость импортов, в т.ч. `_detect_columns`, `_filter_items`,
    `_extract_room`).
- Обновлён `tests/test_references.py` (patch `columns.load_spec_layouts`).
- Поведение не менялось: **642 passed**, ruff clean.
- Шаг закрыт, коммит и push выполнены.

**Сессия «Блок C»** (17.12.2026, приёмка этапа 4):

- Прогон реальной СО `АТ-РД-ВК-С-00-СО12.xlsx` (ВК):
  - 3022 позиции СО → 3022 классифицировано → 1362 WorkItem
    (1341 до обогащения; «Прочее» — 0; PNR 38 + Комплексное 38).
  - Валидация: 13 warning GEN-003 (все — допустимые исключения
    VER-010: подводки/гофра/патрубки/полипропиленовая), 0 critical.
  - Блоки: «Арматура и КИП» 470, «Тепловая изоляция трубопроводов» 235,
    «Трубопроводы» 229, «Санитарные приборы» 205, «Оборудование» 124,
    «Покрытие» 23, «Пусконаладочные работы» 38, «Комплексное опробование» 38.
  - Наименований без ведущего глагола — 0; порядок ORD-001 — 0 critical
    (дедупликация одинаковых позиций — по эталону, source_row_ids сохранены).
- Все 9 замечаний заказчика закрыты: `docs/feedback/issues.yaml`
  (status: closed + verification), `VERIFICATION.md` актуализирован
  (10/10 VER pass).
- Этап 2 закрыт: 2.10 smoke-тесты (78 UI-тестов) — 100%.
- Этап 4: 4.1 (прогон) и 4.2 (сверка) выполнены — 50%.
- Итог: 642 passed, ruff clean. Коммит и push выполнены.

**Сессия «Блок D»** (17.12.2026, этап 3 — SharePoint/Витрокад):

- `vor/sharepoint/models.py` — `SharePointFile` (pydantic, extra=ignore).
- `vor/sharepoint/client.py` — `SharePointClient` (httpx, basic auth):
  `list_files` (REST `GetFolderByServerRelativeUrl('...')/Files`),
  `download_file` (полный URL или серверный путь), `upload_file`
  (`Files/add(url='...',overwrite=true)`), контекст-менеджер.
- `vor/sharepoint/sync.py` — `sync_specifications` + `SyncResult`:
  качает `.xlsx` в `data/input`, парсит и сохраняет в БД через
  `vor.services.specs.import_spec_file` (получил параметр `db_path`);
  не-xlsx пропускает, ошибки по файлам копит в `errors`.
- `vor/services/sharepoint.py` — `is_configured`, `load_from_sharepoint`
  (настройки из `.env`).
- CLI: `main.py load [--discipline] [--folder]` (0/1/2 коды).
- UI: кнопка «Загрузить из SharePoint» во вкладке «Спецификации»
  (проверка настроек, уведомления, обновление таблицы).
- Тесты: `test_sharepoint_client.py` (9), `test_sharepoint_sync.py` (7),
  `test_main.py` (+4), `test_ui.py` (+2, обновлён тест кнопок).
- Итог: **664 passed**, ruff clean. Коммит и push выполнены.

**Сессия «Блок D, ОВ1»** (21.12.2026, этап 5 — дисциплина ОВ1):

- Добавлены справочники дисциплины ОВ1 (отопление):
  - `vor/references/blocks/ОВ1.yaml` — 6 блоков (Покрытие, Тепловая
    изоляция трубопроводов, Трубопроводы, Отопительные приборы,
    Арматура и КИП, Оборудование).
  - `vor/references/templates/ОВ1.yaml` — 6 шаблонов.
  - `vor/references/validators/ОВ1.yaml` — 7 правил (VAL-001 допускает
    «Отопительные приборы»).
- `vor/grouper.py`: «Отопительные приборы» → `WorkType.INSTALLATION`.
- `vor/spec_parser/constants.py`: категория «отопительные приборы» →
  «Отопительные приборы».
- Тесты: `tests/test_ov1.py` (10 — классификатор, маппинг, полный
  пайплайн на синтетической СО ОВ1), +3 в `tests/test_references.py`.
- Ядро (парсер/нормализатор/группировщик/генератор/валидатор) не
  менялось — только справочники (архитектура §12.1).
- Итог: **677 passed**, ruff clean. Коммит и push выполнены.

**Сессия «Блок D, ОВ2–ОВ4»** (21.12.2026, этап 5):

- ОВ2 (вентиляция): `blocks/ОВ2.yaml` — 6 блоков (Покрытие,
  Тепловая изоляция воздуховодов, Воздуховоды,
  Воздухораспределители, Арматура и КИП, Оборудование),
  `templates/ОВ2.yaml` — 6, `validators/ОВ2.yaml` — 7.
- ОВ3 (кондиционирование): `blocks/ОВ3.yaml` — 7 блоков
  (+ Трубопроводы, Воздуховоды), `templates/ОВ3.yaml` — 7,
  `validators/ОВ3.yaml` — 7.
- ОВ4 (противодымная вентиляция): `blocks/ОВ4.yaml` — 7 блоков
  (+ Огнезащита), `templates/ОВ4.yaml` — 7, `validators/ОВ4.yaml` — 7.
- `vor/grouper.py`: маппинг новых блоков (Воздуховоды, Воздухораспределители,
  Тепловая изоляция воздуховодов, Огнезащита).
- `vor/spec_parser/constants.py`: категории «воздуховоды»,
  «воздухораспределители», «огнезащита».
- Тесты: `tests/test_ov234.py` (25 — загрузка справочников,
  классификация, полный пайплайн на синтетических СО для ОВ2–ОВ4).
- Состав блоков ОВ2–ОВ4 типовой; уточняется по реальным СО заказчика.
- Итог: **702 passed**, ruff clean. Коммит и push выполнены.

**Сессия «Блок D, АУПС/АУГПТ/ЭМ»** (21.12.2026, этап 5):

- АУПС (пожарная сигнализация): `blocks/АУПС.yaml` — 6 блоков
  (Оборудование, Приборы и шкафы, Извещатели, Оповещатели,
  Кабельные линии, Огнезащита), `templates/АУПС.yaml` — 6,
  `validators/АУПС.yaml` — 5.
- АУГПТ (газовое пожаротушение): `blocks/АУГПТ.yaml` — 8 блоков
  (+ Трубопроводы, Арматура и КИП, Извещатели, Оповещатели,
  Приборы и шкафы, Кабельные линии, Огнезащита, Оборудование),
  `templates/АУГПТ.yaml` — 8, `validators/АУГПТ.yaml` — 7.
- ЭМ (электромонтаж): `blocks/ЭМ.yaml` — 6 блоков
  (Электрооборудование, Щиты и шкафы, Осветительные приборы,
  Электроустановочные изделия, Кабельные линии, Огнезащита),
  `templates/ЭМ.yaml` — 6, `validators/ЭМ.yaml` — 5.
- `vor/grouper.py`: маппинг новых блоков в `_BLOCK_TO_WORK_TYPE`.
- `vor/spec_parser/constants.py`: паттерны разделов (`ЭМ/ЭК/ЭГ/ЭО`,
  `АУПС`, `АУГПТ`) и категории (`кабельные линии`, `извещатели`,
  `оповещатели`, `приборы и шкафы`, `осветительные приборы`,
  `щиты и шкафы`, `электрооборудование`, `электроустановочные изделия`).
- Тесты: `tests/test_aups_augpt_em.py` (27 — справочники,
  классификация, полный пайплайн на синтетических СО).
- Состав блоков типовой; уточняется по реальным СО заказчика.
- Итог: **729 passed**, ruff clean. Коммит и push выполнены.

**Сессия «Блок D, остальные дисциплины»** (21.12.2026, этап 5):

- Собственные наборы:
  - СКС — 5 блоков/5 шаблонов/5 правил.
  - СОУЭ — 5/5/5.
  - АК, АСУД, АСУЭ — 6/6/5 (блок «Датчики и КИП»).
- На базе родственных справочников: ЭК/ЭГ/ЭО ← ЭМ; ГПТ ← АУГПТ;
  ППА ← АУПС; ВК1/ВК2 ← ВК; ТМ ← ОВ1; ХЦ ← ОВ3.
- `vor/models.py`: `Discipline` дополнен АСУД, АСУЭ, ВК1, ВК2, ТМ, ХЦ
  (обновлён `tests/test_models.py`).
- `vor/grouper.py`: «Датчики и КИП» → `WorkType.INSTALLATION`.
- `vor/spec_parser/constants.py`: разделы `СОУЭ`, `СКС`, `АК`;
  категория «Датчики и КИП».
- Тесты: `tests/test_other_disciplines.py` (43 — справочники, enum,
  классификация, полный пайплайн для СКС/СОУЭ/АК).
- Состав блоков новых дисциплин типовой; уточняется по реальным СО.
- Итог: **772 passed**, ruff clean. Коммит и push выполнены.

**Сессия «Блок D, этап 6 LLM»** (21.12.2026):

- `vor/name_generator/llm_client.py`:
  - `OllamaClient` на httpx (POST `{OLLAMA_HOST}/api/chat`,
    `options.temperature=0.1`, `stream=False`), без пакета `ollama`.
  - Кэш в `llm_cache` (SHA-256 от модели+промпта); ошибки кэша
    не ломают генерацию.
  - Валидация ответа (ведущий глагол, запрет отказных фраз, длина);
    `LLMError` при недоступности/ошибке Ollama.
  - `load_few_shot_examples` — требования из `docs/feedback/issues.yaml`
    с фильтром по дисциплине.
- `vor/name_generator/hybrid.py`: `HybridGenerator` — шаблон (если
  есть) → LLM (если шаблона нет) → шаблонный fallback; `_ensure_verb`.
- `vor/pipeline.py`: `_get_generator` поддерживает hybrid с `db_path`
  (кэш LLM); `fine_tuned` по-прежнему `NotImplementedError`.
- UI: галочка «Использовать LLM (Ollama)» в «Генерации ВОР»; guard
  «Гибрид пока не реализован» удалён; `state.get_generator_type` больше
  не нормализует hybrid→template.
- CLI: `python main.py generate --generator hybrid ...` работает.
- Тесты: `test_llm_client.py` (16), `test_hybrid_generator.py` (7),
  обновлены `test_ui.py`, `test_ui_state.py`.
- Итог: **795 passed**, ruff clean. Коммит и push выполнены.


---

## 2. Что дальше

**Этап 1. Ядро без LLM** (срок: 6–8 дней).

Прогресс: этап 0 — 100%, этап 1 — 100% (✅ завершён).

**Следующая сессия:** этап 6 — установить Ollama + `qwen2.5:7b-instruct`
на машине пользователя и проверить hybrid на реальной СО (покрытие ≥95%,
кэш); этап 3 — живая проверка SharePoint (нужны SHAREPOINT_* в `.env`);
этап 4 — 4.3/4.4 (итерации и согласование с заказчиком); сверка типовых
справочников дисциплин на реальных СО.

**Прогресс:** этап 2 — 100%, этап 3 — 90%, этап 4 — 50%, этап 5 — 100%,
этап 6 — 85%.

---

## 3. Задачи этапа 1

1. [x] **1.1.** `vor/models.py` — Pydantic-модели.
2. [x] **1.2.** `vor/config.py` — настройки (pydantic-settings).
3. [x] **1.3.** `vor/exceptions.py` — кастомные исключения.
4. [x] **1.4.** `vor/utils/logging.py` — настройка loguru.
5. [x] **1.5.** `vor/utils/text.py` — `clean_text`, `normalize_homoglyphs`.
6. [x] **1.6.** `vor/utils/dates.py` — работа с датами.
7. [x] **1.7.** `vor/db.py` — SQLite (22 CRUD-метода, 52 теста).
8. [x] **1.8.1–1.8.4.** `vor/references/` (YAML-справочники + loader + тесты).
9. [x] **1.9.** `vor/spec_parser.py` — парсер СО (18 тестов).
10. [x] **1.10.** `vor/normalizer.py` — нормализатор (11 тестов).
11. [x] **1.11.** `vor/classifier.py` — классификатор.
12. [x] **1.12.** `vor/grouper.py` — группировщик.
13. [x] **1.13.** `vor/name_generator/base.py` — интерфейс.
14. [x] **1.14.** `vor/name_generator/template.py` — генератор шаблонов.
15. [x] **1.15.** `vor/validator.py` — валидатор (30 тестов).
16. [x] **1.16.** `vor/enricher.py` — обогатитель (16 тестов).
17. [x] **1.17.** `vor/excel_builder.py` — сборщик Excel.
18. [x] **1.18.** `vor/pipeline.py` — оркестратор.
19. [x] **1.19.** `main.py` — CLI (9 тестов).
20. [x] **1.20.** Финальные тесты (359 тестов, ≥63, pytest-cov).

Этап 1: ✅ 100% (завершён).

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
- [x] **Первая СО по ВК** — получена:
  `data/input/АТ-РД-ВК-С-00-СО12.xlsx` (этап 4).
- [x] **2.11j — spec_parser под позиционную схему СО — закрыто.**
  Позиционная схема ГОСТ 21.110 (A=№/раздел, B=наименование,
  C=тип/марка, D=код, F=ед., G=кол-во), fallback, LRM-очистка,
  nan-fix. Реальная СО: 1680 позиций, 0 пропущено.
- [x] **2.11k — classifier / blocks/ВК.yaml — закрыто.**
  Расширены паттерны оборудования/фитингов/арматуры/изоляции.
  Классификация на реальном СО: 2509 из 3006 (было 1603),
  497 неклассифицировано — сантехника, обсуждать отдельно.
- [x] **2.11j-fix — пустой type_mark сохраняется — закрыто.**
  `_validate_items` только предупреждает; в `_to_spec_items`
  fallback `type_mark = name`. Парсер возвращает 3006 позиций
  (было 1680).
- [x] **2.11k-fix — fallback block="Прочее" — закрыто.**
  `_create_work_item` подставляет «Прочее» + warning;
  `test_group_unclassified_fallback` добавлен.
- [ ] **GPU** — есть ли для этапа 6 (локальный LLM).
- [x] **2.11r — ORD-001 — закрыто.**
  `_group_key` += `name`; группа = только подряд идущие позиции.
  ORD-001: **74 → 0 critical** (было 65 после шага B). Коммит
  `39d48ee`.
- [x] **2.11q-fix — GEN-003/004 — закрыто.**
  GEN-003 = 9 warning (было 381): только подводки/гофра и 1 труба
  (полипропиленовая — прилагательное). GEN-004 = 0. Ослабление
  валидатора не требуется.
- [x] **2.11o — ⌀, материал для труб/изоляции, м.п. — закрыто.**
  DN 12/16/89/108/110/125/160/250/300; лемматизация материала;
  чугун, ВЧШГ, PE-Xa, NiroSan, КС-сталь; единицы `м.п.`;
  GEN-003/004 только для труб `м.п.`; RWL/минерал → изоляция.
- [x] **2.11s — суффикс « с изоляцией» — закрыто.**
  Убран из `template.py` (изоляция поглощена, но в тексте
  не выводится — как в эталоне).
- [ ] **2.11e — ПНР с коротким кодом системы («В1»).**
- [x] **2.11h-fix — прошивные маты — закрыто.**
  `_INSULATION_TYPES` + `прошивн`/`wired mat`/`мат` → «прошивными
  матами». Окожушка остаётся отдельной строкой блока «Тепловая
  изоляция» (по эталону, GEN-003/004 её не проверяют).
- [ ] **Push отложен.** origin/main (`1043b954`) впереди на 6
  коммитов → push упадёт с `fetch first`. HEAD = `97d1ef8` (2.12-fix ч.5) + docs,
  **50 коммитов** вне origin (49 до docs-коммита). Merge несовместим (наши тесты на
  origin-коде: 330 passed, 35 failed). A + B портированы.
  См. раздел 9.1.
- [x] **Merge origin (отложен) — заменён портированием.**
  Шаги A (spec_layouts + loader) и B (_absorb_insulation по
  диаметру) выполнены. Осталось решить, брать ли что-то ещё из
  origin/spec_parser.py. Резерв — ветка `main-local` (4d48f2c).
- [x] **2.12 — оформление по эталону — закрыто.**
  Шапка C–E, A/B скрыты, ширины эталона, лист «Сопроводительная
  записка», имя файла `ВОР-<spec_code>.xlsx`. VER-011 закрыт.
- [x] **2.12-fix — ревизия/дата/шифр из СО — закрыто.**
  `parse_spec_meta`; реальная ВОР: `РЕВ. 01` / `2026-10-07`.
- [x] **2.12-fix ч.3–ч.5 — закрыто.** Заливки по эталону
  (`FFDEEBF7` блок / `FFFFE699` система); записка B=120, wrap_text,
  `\n`/merge только на записке. 499 passed.
- [ ] **14 warning — не ошибки.** GEN-003 «не указан материал»
  у трубопроводов ⌀12/15/40/50/100/110: материал не указан в СО
  либо прилагательное не совпало с каноном. 0 critical.
  Ослабление валидатора не требуется.
- [ ] **Этап 2:** 2.10 (финальные smoke-тесты UI). 2.1–2.9 закрыты.
- [ ] **Блоки B–E плана аудита** (17.12.2026): рефакторинг UI →
  сервисный слой, разбиение `db.py`/`spec_parser.py`, SharePoint
  (этап 3), справочники ОВ, гибридный LLM (этап 6).
- [ ] **Грамматические ошибки эталона.** «Монтаж повышения давления»
  (без «установки»), «Монтаж Шкаф управления» (без склонения) —
  мы исправляем намеренно; при сверке объяснить заказчику.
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
    5. AGENTS.md — правила.

    Дальше:
    - Этап 1 закрыт, этап 2 — 85% (2.1–2.9 закрыты).
    - На 17.12.2026: 615 passed, 0 failed.
    - main == origin/main, push выполнен.
    - Дальше: 2.10 (smoke-тесты), блоки B–E плана аудита.
    - Твоя роль: исполнитель (Kilo Code, режим code).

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

## 9. Отложенный merge с origin

(26.10.2026):

Состояние:
- origin содержит старую параллельную работу (2.11a + частичный
  2.11d-f): 473dead, 1043b95, 643ca2e, 12871d7, e6403d0, e3c136a.
- Наши 16 локальных коммитов (2.11j-fix … 2.11q).
- Пересечение — 11 файлов, origin-only — 10 (включая переписанный
  spec_parser.py, loader.py, spec_layouts.yaml).

Проверки:
- Origin-тесты на origin-коде: 403 passed, 1 failed
  (test_full_pipeline_empty).
- Наши тесты на origin-коде: 330 passed, 35 failed + import error
  (restore_latin_homoglyphs отсутствует).
- Вывод: линии несовместимы. Merge «как есть» даст 35 упавших
  тестов и сломанный пайплайн.

План (не merge, а портирование):
- [x] Шаг A (`b722911`): `loader.py` + `spec_layouts.yaml` из
  origin, YAML override в `_detect_columns`. Тесты добавлены.
- [x] Шаг B (`8fa8300`): `_absorb_insulation` по диаметру из
  origin, `grouper.py` + тесты.
- [x] Шаг C: push выполнен. **Закрыто 17.12.2026** — на 17.12.2026
  `git rev-list --left-right --count main...origin/main` = `0 0`
  (полностью синхронизированы). Расхождение веток снято.

Ветка main-local (4d48f2c) — резервная копия.

Запрещено: force-push, rebase (AGENTS.md).

---

## 9.1. Push — ЗАКРЫТО (17.12.2026)

Раньше push был отложен (описание ниже — историческое). На 17.12.2026
ветки синхронизированы: `main == origin/main` (`0 0`), `main-local` —
устаревший резерв без уникальных коммитов (`main...main-local` = `108 0`).

(27.10.2026, историческое):

Состояние:
- **HEAD = `431d5ca`** (2.9) + docs-коммит; **1 коммит вне
  origin/main** (`git rev-list --count origin/main..HEAD`).
- origin/main = `f900cd8`; origin не впереди (0).
- 503 passed, 0 failed; 1450 WorkItem, **14 ошибок (0 critical)**.
- Merge origin выполнен ранее (`3af7622`, стратегия ours).
- Push — после подтверждения человека (шаг 3). Force-push запрещён.

Причина прошлых задержек: прямой merge был несовместим (наши тесты
на origin-коде дают 330/35). Мы **портировали** лучшее из origin
(A + B), затем выполнили merge с приоритетом main-local.

Проверки перед push: `pytest tests/ -q` → 503 passed;
`git status --short` → пусто; `git rev-list --count HEAD..origin/main`
→ 0. Force-push запрещён AGENTS.md.

---

## 10. Ссылки

- `README.md` — общее описание проекта.
- `AGENTS.md` — правила для ИИ.
- `docs/context/README.md` — навигация по контексту.
- `docs/context/TASKS.md` — полный список задач.
- `docs/Дорожная_карта_1.1.md` — стратегия.
- `docs/ТЗ_1.1.md` — ТЗ.

---

**Конец HANDOFF.md.**
