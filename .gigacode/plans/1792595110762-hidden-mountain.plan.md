# План задачи 1.16 — `vor/enricher.py` (Обогатитель)

## 1. Что делает enricher

Модуль принимает `list[WorkItem]` (результат grouper → name_generator)
и **добавляет новые WorkItem** к существующему списку:

1. **ПНР** — по одной на каждую уникальную систему (`system`).
2. **Комплексное опробование** — одна строка в конец списка.

**Возвращает:** `list[WorkItem]` — расширенный список (оригинальные + новые).

---

## 2. Две строки на систему (ФТ-7.1 + ФТ-7.2)

### 2.1. Правила

Для каждого **уникального** `system` в списке WorkItem создаются **ДВЕ**
WorkItem:

1. **ПНР на индивидуальные испытания** (work_type=PNR).
2. **Участие в комплексном (совместном) опробовании** (work_type=COMPLEX_TEST).

Если `system` пустой (`""`) — строки не создаются.
Если система уже имеет WorkItem с `is_pnr=True` — дубликат ПНР не создаём.
Если система уже имеет WorkItem с `is_complex=True` — дубликат
"участия" не создаём.

### 2.2. Строка 1 — ПНР на индивидуальные испытания

| Поле | Значение |
|------|----------|
| `source_row_ids` | Все `source_row_ids` всех WorkItem этой системы |
| `discipline` | Как у WorkItem системы |
| `block` | `"Пусконаладочные работы"` |
| `system` | Значение `system` |
| `work_name` | `"ПНР на индивидуальные испытания системы \"{system}\""` |
| `unit` | `"компл."` |
| `quantity` | `1` |
| `work_type` | `WorkType.PNR` |
| `is_pnr` | `True` |
| `is_complex` | `False` |
| `has_insulation` | `False` |
| `type_mark` | `None` |
| `material` | `None` |
| `diameter` | `None` |

### 2.3. Строка 2 — Участие в комплексном опробовании

| Поле | Значение |
|------|----------|
| `source_row_ids` | Все `source_row_ids` всех WorkItem этой системы |
| `discipline` | Как у WorkItem системы |
| `block` | `"Комплексное опробование"` |
| `system` | Значение `system` |
| `work_name` | `"Участие в комплексном (совместном) опробовании системы \"{system}\""` |
| `unit` | `"компл."` |
| `quantity` | `1` |
| `work_type` | `WorkType.COMPLEX_TEST` |
| `is_pnr` | `False` |
| `is_complex` | `True` |
| `has_insulation` | `False` |
| `type_mark` | `None` |
| `material` | `None` |
| `diameter` | `None` |

### 2.4. Порядок вставки

Для каждой системы — ДВЕ строки вставляются **после** всех обычных
WorkItem этой системы (сразу друг за другом: сначала ПНР, потом участие).

Пример: система "В1" имеет WorkItem [W1, W2, W3]. В результате:
```
[... W1, W2, W3, ПНР_В1, Участие_В1, ...]
```

### 2.5. Общее комплексное опробование

**УДАЛЕНО.** Больше нет одной строки "Комплексное опробование" на всю ВОР.
Вместо этого — для каждой системы своя строка "Участие в комплексном
опробовании". Итого: 2 × N строк, где N — число систем.

---

## 3. УДАЛЕНО

Общая строка "Комплексное опробование" на всю ВОР больше не нужна.
Каждая система имеет свою строку "Участие в комплексном опробовании".

Итого на N систем: 2 × N строк (ПНР + участие).

---

## 4. Функциональный интерфейс

```python
def enrich_items(
    items: list[WorkItem],
    discipline: str,
) -> list[WorkItem]:
    """Обогастить список WorkItem: добавить ПНР и комплексное.

    Args:
        items: Список WorkItem (из grouper + name_generator).
        discipline: Код дисциплины (для логирования).

    Returns:
        Расширенный список WorkItem.
    """
```

### 4.1. Внутренние функции

- `_collect_systems(items)` → `dict[str, list[WorkItem]]` — группирует
  WorkItem по system, собирает все row_ids.
- `_create_pnr_item(system, systems_data)` → `WorkItem` — создаёт ПНР.
- `_create_complex_participation_item(system, systems_data)` → `WorkItem` —
  создаёт "Участие в комплексном опробовании".
- `_interleave_after_system(original, new_items)` → `list[WorkItem]` —
  вставляет ПНР и участие после WorkItem каждой системы.

---

## 5. Файлы для создания

1. **`vor/enricher.py`** — модуль обогатителя.
2. **`tests/test_enricher.py`** — тесты.

---

## 6. Тесты (`tests/test_enricher.py`)

Минимум **12–14 тестов**:

| № | Тест | Что проверяет |
|---|------|---------------|
| 1 | `test_enrich_empty` | Пустой список → пустой |
| 2 | `test_enrich_single_system` | 1 система → 2 строки (ПНР + участие) |
| 3 | `test_enrich_multiple_systems` | 3 системы → 6 строк (3×ПНР + 3×участие) |
| 4 | `test_enrich_pnr_quantity` | ПНР quantity = 1 |
| 5 | `test_enrich_pnr_unit` | ПНР unit = "компл." |
| 6 | `test_enrich_pnr_work_type` | ПНР work_type = PNR |
| 7 | `test_enrich_pnr_source_row_ids` | ПНР source_row_ids = объединение row_ids системы |
| 8 | `test_enrich_pnr_work_name` | ПНР work_name содержит название системы |
| 9 | `test_enrich_complex_participation_work_type` | Участие work_type = COMPLEX_TEST |
| 10 | `test_enrich_complex_participation_work_name` | Участие work_name содержит название системы |
| 11 | `test_enrich_complex_participation_is_complex` | Участие is_complex=True |
| 12 | `test_enrich_order_preserved` | Порядок оригинальных WorkItem не нарушен |
| 13 | `test_enrich_pnr_after_system` | ПНР+участие вставлены после WorkItem системы |
| 14 | `test_enrich_no_duplicate_pnr` | Если ПНР уже есть — дубликат не создан |
| 15 | `test_enrich_no_duplicate_complex_participation` | Если участие уже есть — дубликат не создан |
| 16 | `test_enrich_empty_system_skipped` | Пустой system → нет строк

---

## 7. Интеграция с pipeline

После реализации 1.16, pipeline.py (задача 1.18) вызовет:

```python
# pipeline.py (будущий код)
from vor.enricher import enrich_items

work_items = enrich_items(named_items, discipline)
```

---

## 8. Риски и ограничения

- **Нет данных для тестирования.** Реальная СО по ВК отсутствует
  (открытый вопрос в HANDOFF.md). Тесты будут на синтетических данных.
- **Генерация work_name.** Enricher сам заполняет work_name.
  name_generator ПНР не видит — это правильно, т.к. work_name
  уже сформирован.
- **Порядок.** ПНР+участие вставляются после WorkItem системы —
  это важно для order_preserved валидатора. Нужно убедиться,
  что ПНР не нарушают проверку порядка (ПНР — не монтаж/установка,
  а идёт после всех позиций системы).
- **2×N строк.** Для 10 систем — 20 дополнительных строк.
  Это нужно учитывать при подсчёте количества позиций.

---

## 9. Порядок реализации

1. Создать `vor/enricher.py` с функцией `enrich_items()`.
2. Создать `tests/test_enricher.py` с 8–10 тестами.
3. Запустить тесты: `pytest tests/test_enricher.py -v`.
4. Запустить линтер: `ruff check vor/enricher.py`.
5. Запустить форматирование: `black vor/enricher.py tests/test_enricher.py`.
6. Обновить `TASKS.md` (1.16 → [x], прогресс 72% → 76%).
7. Обновить `HANDOFF.md` (записать сессию 1.16).
8. `git add . && git commit -m "feat: добавить обогатитель (ПНР, комплексные)" && git push`.

---

## 10. Верификация

- `pytest tests/test_enricher.py -v` — все тесты зелёные.
- `pytest tests/ -v` — все существующие тесты всё ещё зелёные.
- `ruff check vor/enricher.py tests/test_enricher.py` — без ошибок.
- `black vor/enricher.py tests/test_enricher.py` — форматирование применено.
- `isort vor/enricher.py tests/test_enricher.py` — импорты отсортированы.
