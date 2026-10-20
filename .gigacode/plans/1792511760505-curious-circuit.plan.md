# План: ЗАДАЧА 1.15 — `vor/validator.py` (валидатор)

---

## 1. ЦЕЛЬ

Создать модуль `vor/validator.py`, который:
- Загружает правила валидации из `vor/references/validators/<discipline>.yaml`
- Проверяет `list[WorkItem]` по каждому правилу
- Возвращает `list[ValidationError]`

---

## 2. ОТВЕТЫ НА ВОПРОСЫ ПЛАНА

### 2.1. Организация check-функций

**Решение:** `dict[str, Callable]` — реестр внутри модуля.

Каждая check-функция принимает `(work_item: WorkItem, params: dict[str, Any])` и возвращает `list[ValidationError]` (пустой — нет ошибки, непустой — одна или более ошибок).

Почему не `bool + message`: потому что одно правило может породить несколько ошибок (например, `order_preserved` проверяет все пары). Возврат `list[ValidationError]` унифицирует обработку.

### 2.2. Стратегия валидации

**Решение:** проверять ВСЕ WorkItem по ВСЕМ правилам. Не останавливаться ни на чём.

Почему: заказчику нужен полный отчёт о всех замечаниях, а не только первая ошибка. Severity (critical/warning/info) позволяет UI/пайплайну фильтровать.

### 2.3. ORD-001 `order_preserved`

**Решение:** это правило проверяет, что `source_row_ids` всех WorkItem идут в неубывающем порядке (каждый следующий WorkItem имеет source_row_ids, которые идут ПОСЛЕ предыдущего).

Реализация: итерация по списку WorkItem, проверка что `min(work_item.source_row_ids)` текущего элемента > `max(prev.source_row_ids)` предыдущего. Если порядок нарушен — генерировать ValidationError.

Это правило проверяет **внутреннюю согласованность** результата генератора, а не сравнивается с исходным списком SpecItem.

### 2.4. Тесты

**Решение:** `tests/test_validator.py` — 27 тестов:
- 3 теста на загрузку правил и реестр check-функций
- 3 теста на каждый check (9 правил × 3 = 27, но некоторые объединим)
- Фактически: ~20-22 тестовых случая

---

## 3. АРХИТЕКТУРА МОДУЛЯ

```
vor/validator.py
├── CheckFunc = Callable[[WorkItem, dict], list[ValidationError]]
├── _CHECKS: dict[str, CheckFunc]  ← реестр
├── validate(items: list[WorkItem], discipline: str) -> list[ValidationError]
├── _load_rules(discipline: str) -> list[dict]  ← обёртка над loader
├── _must_contain_any(work_item, params) -> list[ValidationError]
├── _block_not_empty(work_item, params) -> list[ValidationError]
├── _material_present(work_item, params) -> list[ValidationError]
├── _diameter_present(work_item, params) -> list[ValidationError]
├── _quantity_positive(work_item, params) -> list[ValidationError]
├── _insulation_separate_line(work_item, params) -> list[ValidationError]
├── _block_is_valves(work_item, params) -> list[ValidationError]
├── _no_water_meter_block(work_item, params) -> list[ValidationError]
└── _order_preserved(items, params) -> list[ValidationError]
```

**Важное отличие:** `_order_preserved` принимает `list[WorkItem]` (весь список), а не один `WorkItem`. Это единственная check-функция такого типа.

---

## 4. DETAIL: CHECK-ФУНКЦИИ

### GEN-001: `must_contain_any`
- **params:** `words: list[str]` (["Монтаж", "Установка"])
- **Логика:** `work_name.lower()` содержит хотя бы одно слово из `params["words"]`
- **Возврат:** `[ValidationError]` если ни одно слово не найдено

### GEN-002: `block_not_empty`
- **params:** нет
- **Логика:** `len(work_item.block) > 0`
- **Возврат:** `[ValidationError]` если блок пустой

### GEN-003: `material_present`
- **params:** нет
- **Логика:** `work_item.material is not None`
- **Возврат:** `[ValidationError]` если материал отсутствует

### GEN-004: `diameter_present`
- **params:** нет
- **Логика:** `work_item.diameter is not None`
- **Возврат:** `[ValidationError]` если диаметр отсутствует

### GEN-005: `quantity_positive`
- **params:** нет
- **Логика:** `work_item.quantity > 0`
- **Возврат:** `[ValidationError]` если количество ≤ 0

### INS-001: `insulation_separate_line`
- **params:** `block_pattern: str` ("Тепловая изоляция")
- **Логика:** Grouper (1.12) поглощает изоляцию в трубы — объединяет одинаковые изоляции в одну WorkItem с `source_row_ids = [1, 2]` (это норма, не ошибка). Поэтому проверка `source_row_ids > 1` **неверна**.
- **Правильная логика:** если `block_pattern` ("Тепловая изоляция") содержится в `work_item.block` — это аномалия. Grouper уже должен был поглотить изоляцию. Появление отдельной WorkItem с блоком "Тепловая изоляция" означает баг группировщика (или позиция не была поглощена). Это **warning**.
- **Возврат:** `[ValidationError]` если блок содержит паттерн "Тепловая изоляция" (т.е. изоляция не была поглощена grouper'ом)

### VAL-001: `block_is_valves`
- **params:** `forbidden_blocks: list[str]` (["Трубопроводная арматура"])
- **Логика:** `work_item.block` не должен быть в `forbidden_blocks`
- **Возврат:** `[ValidationError]` если блок запрещён

### VAL-002: `no_water_meter_block`
- **params:** `forbidden_blocks: list[str]` (["Водомерные узлы"])
- **Логика:** `work_item.block` не должен быть в `forbidden_blocks`
- **Возврат:** `[ValidationError]` если блок запрещён

### ORD-001: `order_preserved`
- **params:** нет
- **Логика:** итерируем по `items`, для каждого элемента i > 0: `min(items[i].source_row_ids) > max(items[i-1].source_row_ids)`. **Строго больше** (`>`), не `>=`. Если `==` — позиции пересекаются, это ошибка.
- **Возврат:** `[ValidationError]` для каждой пары с нарушенным порядком

---

## 5. ФУНКЦИЯ `validate()` — ОСНОВНОЙ ТОЧКА ВХОДА

```python
def validate(items: list[WorkItem], discipline: str = "ВК") -> list[ValidationError]:
    """Проверить список WorkItem по правилам дисциплины.

    Args:
        items: Список позиций ВОР.
        discipline: Код дисциплины.

    Returns:
        Список ошибок валидации (пустой — всё ок).
    """
    rules = _load_rules(discipline)
    errors: list[ValidationError] = []

    for rule in rules:
        check_name = rule["check"]
        params = rule.get("params", {})
        check_fn = _CHECKS.get(check_name)

        if check_fn is None:
            logger.error("Неизвестный check: {}", check_name)
            continue

        # Вызвать check для каждого WorkItem
        # Нюанс: order_preserved принимает весь список, а не один item
        if check_name == "order_preserved":
            errors.extend(check_fn(items, params))  # весь список
        else:
            for item in items:
                errors.extend(check_fn(item, params))  # каждый item

    return errors
```

---

## 6. ФАЙЛЫ ДЛЯ СОЗДАНИЯ/ИЗМЕНЕНИЯ

| Файл | Действие |
|------|----------|
| `vor/validator.py` | **Создать** — модуль валидатора |
| `tests/test_validator.py` | **Создать** — тесты |
| `docs/context/TASKS.md` | **Обновить** — отметить 1.15 как `[x]` |
| `HANDOFF.md` | **Обновить** — записать прогресс |

---

## 7. СТИЛЬ КОДА (согласно AGENTS.md)

- **Импорты:** pydantic, yaml (через loader), loguru, typing
- **Логирование:** `from loguru import logger`
- **Модели:** использовать `ValidationError` из `vor.models`
- **Docstrings:** формат как в ARCHITECTURE.md (раздел 10.3)
- **Именование:** snake_case для функций, `_` для приватных
- **Нет try/except для валидации** — Pydantic модели сами валидируются

---

## 8. ТЕСТЫ — `tests/test_validator.py`

### 8.1. Загрузка и реестр (3 теста)
1. `test_load_rules_returns_list` — правила загружаются
2. `test_all_checks_registered` — все 9 check-функций в реестре
3. `test_unknown_check_logged` — неизвестный check логирует ошибку

### 8.2. Check-функции (по 2-3 на каждое правило)

| Правило | Тесты |
|---------|-------|
| GEN-001 | `test_must_contain_any_pass` ("Монтаж труб"), `test_must_contain_any_fail` ("ПНР труб"), `test_must_contain_any_installation` ("Установка насоса") |
| GEN-002 | `test_block_not_empty_pass`, `test_block_not_empty_fail` |
| GEN-003 | `test_material_present_pass`, `test_material_present_fail` |
| GEN-004 | `test_diameter_present_pass`, `test_diameter_present_fail` |
| GEN-005 | `test_quantity_positive_pass`, `test_quantity_zero_fail`, `test_quantity_negative_fail` |
| INS-001 | `test_insulation_separate_pass` (блок ≠ "Тепловая изоляция"), `test_insulation_separate_fail` (блок содержит "Тепловая изоляция" — не поглощена grouper'ом) |
| VAL-001 | `test_block_is_valves_pass`, `test_block_is_valves_fail` |
| VAL-002 | `test_no_water_meter_pass`, `test_no_water_meter_fail` |
| ORD-001 | `test_order_preserved_pass` (строгий `>`), `test_order_preserved_fail` (пересечение `==`), `test_order_preserved_single` (один item), `test_order_preserved_empty` (пустой список) |

**Итого:** ~22 тестовых случая.

---

## 9. ПОРЯДОК ДЕЙСТВИЙ

1. Создать `vor/validator.py` со всеми 9 check-функциями и `validate()`
2. Создать `tests/test_validator.py` с ~22 тестами
3. Запустить тесты: `.venv\Scripts\python.exe -m pytest tests/test_validator.py -v`
4. Запустить линтер: `.venv\Scripts\python.exe -m ruff check vor/validator.py`
5. Обновить `docs/context/TASKS.md` (отметить 1.15 как `[x]`)
6. Обновить `HANDOFF.md`
7. `git add .` → `git commit -m "feat: добавить валидатор (vor/validator.py)"` → `git push`

---

## 10. РИСКИ

1. **ORD-001 и пустой список:** если `items` пуст — правило должно возвращать пустой список ошибок.
2. **INS-001 и группировка:** Grouper поглощает изоляцию в трубы, поэтому появление WorkItem с блоком "Тепловая изоляция" — аномалия (не поглощена). Проверяем наличие паттерна в block, а не `source_row_ids`.
3. **ORD-001 строгий `>`:** `min(items[i].source_row_ids) > max(items[i-1].source_row_ids)`, не `>=`.
3. **Кэш loader.py:** `load_validators` использует `@functools.cache`. Если тесты меняют YAML — нужно вызывать `clear_cache()` перед тестами.

---

## 11. ПРОВЕРКА ГОТОВНОСТИ

- [ ] `pytest tests/test_validator.py -v` — все тесты зелёные
- [ ] `ruff check vor/validator.py` — без ошибок
- [ ] `ruff check tests/test_validator.py` — без ошибок
- [ ] `TASKS.md` обновлён (1.15 → `[x]`)
- [ ] `HANDOFF.md` обновлён
- [ ] Коммит и push выполнены
- [ ] `git log --oneline -3` показывает новый коммит
