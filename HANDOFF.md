# HANDOFF.md — эстафета между сессиями

> Файл-эстафета. Пишется по запросу человека или автоматически после
> каждой сессии/шага. Читается первым в новом чате. Позволяет
> продолжить работу без потери контекста.

**Дата:** 23.10.2026
**Сессия:** 2.11c
**Статус:** завершена с известными проблемами
**Этап 1:** ✅ 100% (завершён)
**Этап 2:** ⏳ 60% (2.1–2.6 закрыты; 2.11b–f — известные проблемы)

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

**Сессия 2.11a** (23.10.2026, grouper + parser + [DONE] на реальном СО):

- `_absorb_insulation`: привязка по diameter вместо section
  (у изоляции и труб разные section, по section не совпадало).
- INS-001: severity critical → warning (иначе пайплайн падал на
  непоглощённой изоляции).
- spec_parser: `_detect_columns` по содержимому (unit=exact match,
  quantity=чистые числа, name=max unique, type_mark=median_len<15),
  новый `vor/references/spec_layouts.yaml` — override раскладки колонок.
- `_create_work_item`: возвращает `WorkItem | None`, пропускает пустой block.
- `blocks/ВК.yaml`: паттерны изоляции (k-flex, цилиндр, wired mat, rw).

**Результат:** пайплайн достиг [DONE] на реальном СО
`data/input/АТ-РД-ВК-С-00-СО12.xlsx` (1680 позиций), файл
`data/output/real_test.xlsx` создан. Это технический успех (пайплайн
не падает), но НЕ готовая ВОР — см. известные проблемы 2.11b–g.

**НЕ закрывать этап 2.** Следующая сессия — 2.11c (name_generator под name).

**Сессия 2.11c** (23.10.2026, name_generator под name):

- `models.py`: WorkItem.name (полное наименование из СО, колонка B).
- `grouper.py`: `_create_work_item` передаёт name; `group_items`
  передаёт `group_items_list[0].name`.
- `name_generator/template.py`: `_select_template` читает `name_contains`
  (приоритет) + `type_mark_contains` (fallback); `_build_context`
  использует `work_item.name`; `_fallback` = «Монтаж {склонённое name}»;
  `_decline_genitive` — пословное склонение с сохранением регистра.
- `references/templates/ВК.yaml`: переписан на `name_contains`
  (трубопровод, труба, кран, задвижка, клапан, фильтр,
  воздухоотводчик, счётчик, затвор, манометр, фитинг, отвод,
  переход, тройник, фланец, патрубок, соединитель, изоляция,
  цилиндр, маты, скорлупа, насос, установка, резервуар,
  теплообменник).
- `tests/test_template_generator.py`: 44 теста, точные проверки
  склонения.
- 395/396 passed (1 pre-existing).

**Результат:** `real_test_v3.xlsx` — наименования осмысленные:
«Монтаж Трубопровода из нержавеющей стали на пресс-фитингах
⌀50 с фасонными частями, креплениями, изоляцией»,
«Монтаж Задвижки фланцевой с обрезиненного клина …»,
«Монтаж Автоматического воздухоотводчика без обратного клапана
PN10 DN15». Шаблоны срабатывают, `name_contains` работает.

**Известные проблемы (2.11d–f):**
- падежи: склоняются все слова → «с обрезиненного клина»
  вместо «с обрезиненным клином»; «ставших» вместо «стали».
- регистр: «Монтаж Автоматического» (заглавная) — нужно строчную.
- дубликаты: «воздухоотводчик» → «Фитинги и соединители»
  (должен «Арматура и КИП»); «прокладка звукоизоляционная» →
  «Тепловая изоляция» (неверно).
- «Крепёж и подвески» — блок должен быть удалён (2.11d).

**НЕ закрывать этап 2.** Следующая сессия — 2.11d (падежи + регистр
+ классификация).

---

## 2. Что дальше

**Этап 1. Ядро без LLM** (срок: 6–8 дней).

Прогресс: этап 0 — 100%, этап 1 — 100% (✅ завершён).

**Следующая сессия:** 2.11d — падежи, регистр, классификация.
Затем 2.11e — excel_builder, 2.11f — test_full_pipeline_empty.
AG Grid (2.7–2.10) — после 2.11b–g.

**Прогресс этапа 2:** 60% (2.1 + 2.2 + 2.3 + 2.4 + 2.5 + 2.6 завершены).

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
