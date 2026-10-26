# DATABASE.md — схема базы данных vor-builder

> Описание схемы БД (SQLite).
> Читается после ARCHITECTURE.md.
> Обновляется при изменении схемы (миграции).
> Формат — рабочий документ.

**Версия:** 1.0
**Дата:** 14.10.2026
**СУБД:** SQLite 3.45+
**Файл:** data/vor.db

---

## 1. Общее

**СУБД:** SQLite. Выбрана потому что:

- Локальное приложение (один пользователь).
- Не нужен отдельный сервер.
- Простая миграция (один файл).
- Достаточно для объёмов (десятки тысяч строк).

**Файл:** `data/vor.db` (в .gitignore).

**Миграции:** Alembic не используем (избыточно для локального
приложения). Схема создаётся при первом запуске из `vor/db.py`.

**Подключение:** `sqlite3` (stdlib) или через `SQLAlchemy` (если
понадобится ORM — решим на этапе 1).

**Рекомендация:** начать с чистого `sqlite3` (проще, меньше
зависимостей). Если станет сложно — перейти на SQLAlchemy.

---

## 2. Таблицы

Всего 6 таблиц:

1. `specifications` — загруженные СО.
2. `vor_documents` — сгенерированные ВОР.
3. `vor_traceability` — прослеживаемость «ВОР ↔ СО».
4. `vor_feedback` — реестр замечаний.
5. `references_` — кэш YAML-справочников.
6. `llm_cache` — кэш LLM-ответов (этап 2).

---

## 3. Таблица `specifications`

**Назначение:** загруженные спецификации оборудования.

**Поля:**

| Поле | Тип | Описание |
|------|-----|----------|
| id | INTEGER PRIMARY KEY AUTOINCREMENT | ID |
| spec_code | TEXT NOT NULL | Шифр (АТ-РД-ВК-С-00) |
| revision | TEXT NOT NULL | Ревизия (РЕВ. 03) |
| revision_date | DATE NOT NULL | Дата ревизии |
| discipline | TEXT NOT NULL | Дисциплина (ВК, ОВ1, ...) |
| source_file | TEXT | Путь к исходному xlsx |
| source_hash | TEXT | SHA-256 файла |
| parsed_data | JSON | Распарсенные позиции |
| status | TEXT DEFAULT 'draft' | draft / approved |
| created_at | TIMESTAMP | Дата создания |
| updated_at | TIMESTAMP | Дата обновления |

**Уникальность:** `UNIQUE(spec_code, revision)` — нельзя загрузить
одну и ту же СО дважды.

**Пример `parsed_data`:**

    {
      "sections": [
        {
          "code": "В1.2",
          "name": "Водопровод В1.2",
          "items": [
            {
              "row_id": 15,
              "code": "ТР-001",
              "type_mark": "Труба нерж. ⌀100",
              "name": "Труба из нержавеющей стали",
              "unit": "м",
              "quantity": 3.5
            }
          ]
        }
      ]
    }

---

## 4. Таблица `vor_documents`

**Назначение:** сгенерированные ведомости объёмов работ.

**Поля:**

| Поле | Тип | Описание |
|------|-----|----------|
| id | INTEGER PRIMARY KEY AUTOINCREMENT | ID |
| spec_id | INTEGER NOT NULL | FK → specifications.id |
| vor_code | TEXT | Шифр ВОР |
| revision | TEXT | Ревизия |
| revision_date | DATE | Дата ревизии |
| output_file | TEXT | Путь к сгенерированному xlsx |
| generator_version | TEXT | Версия генератора (template-v1.0) |
| metrics | JSON | Метрики (кол-во позиций и т.д.) |
| status | TEXT DEFAULT 'draft' | draft / approved / sent |
| created_at | TIMESTAMP | Дата создания |

**Связь:** `FOREIGN KEY (spec_id) REFERENCES specifications(id)`.

**Пример `metrics`:**

    {
      "total_items": 100,
      "grouped_items": 60,
      "compression_ratio": 0.6,
      "validation_errors": 2,
      "critical_errors": 0,
      "warnings": 2,
      "ai_generated": 0,
      "template_generated": 60
    }

---

## 5. Таблица `vor_traceability`

**Назначение:** прослеживаемость — какая позиция ВОР из какой
позиции СО.

**Поля:**

| Поле | Тип | Описание |
|------|-----|----------|
| id | INTEGER PRIMARY KEY AUTOINCREMENT | ID |
| vor_id | INTEGER NOT NULL | FK → vor_documents.id |
| vor_row | INTEGER NOT NULL | Номер строки в итоговом xlsx |
| spec_row_id | INTEGER NOT NULL | row_id из specifications.parsed_data |

**Зачем:** требование заказчика — каждая позиция ВОР должна ссылаться
на позицию СО. Это позволяет:

- Проверять, что ничего не потеряно.
- Отслеживать, откуда взялась позиция.
- Сверять с СО.

**Пример:**

Позиция ВОР «Монтаж трубопровода из нержавеющей стали ⌀100» объединяет
3 позиции СО (row_id 15, 16, 17). В таблице будет 3 строки:

    vor_id=5, vor_row=12, spec_row_id=15
    vor_id=5, vor_row=12, spec_row_id=16
    vor_id=5, vor_row=12, spec_row_id=17

---

## 6. Таблица `vor_feedback`

**Назначение:** реестр замечаний к ВОР (feedback loop).

**Поля:**

| Поле | Тип | Описание |
|------|-----|----------|
| id | INTEGER PRIMARY KEY AUTOINCREMENT | ID |
| vor_id | INTEGER NOT NULL | FK → vor_documents.id |
| issue_text | TEXT NOT NULL | Текст замечания |
| severity | TEXT | critical / warning / info |
| affected_rows | JSON | Строки, к которым относится |
| fix_description | TEXT | Описание исправления |
| status | TEXT DEFAULT 'open' | open / fixed / rejected |
| created_at | TIMESTAMP | Дата создания |
| fixed_at | TIMESTAMP | Дата исправления |

**Зачем:** заказчик даёт замечания → мы фиксируем → исправляем →
используем для улучшения справочников и LLM (этап 2).

**Пример `affected_rows`:**

    [12, 15, 18]

---

## 7. Таблица `references_`

**Назначение:** кэш YAML-справочников.

**Зачем:** YAML — источник правды, но иногда нужно быстро найти
по ключу. Таблица — кэш.

**Поля:**

| Поле | Тип | Описание |
|------|-----|----------|
| id | INTEGER PRIMARY KEY AUTOINCREMENT | ID |
| ref_type | TEXT NOT NULL | material / diameter / block / template |
| discipline | TEXT | Дисциплина (NULL = общий) |
| key | TEXT NOT NULL | Ключ |
| value | TEXT NOT NULL | Значение |
| aliases | JSON | Альтернативные написания |
| priority | INTEGER DEFAULT 0 | Приоритет при конфликтах |

**Уникальность:** `UNIQUE(ref_type, discipline, key)`.

**Когда использовать:**

- Поиск материала по алиасу («нерж.» → «нержавеющая сталь»).
- Поиск блока по паттерну.
- Кэш для быстрого доступа.

**Пример:**

    ref_type='material', discipline=NULL,
    key='stainless_steel', value='нержавеющая сталь',
    aliases='["нерж.", "нержавейка", "AISI304", "12Х18Н10Т"]'

---

## 8. Таблица `llm_cache`

**Назначение:** кэш LLM-ответов (этап 2).

**Зачем:** LLM медленная (~10 сек/запрос). Если та же позиция
встречается снова — берём из кэша.

**Поля:**

| Поле | Тип | Описание |
|------|-----|----------|
| id | INTEGER PRIMARY KEY AUTOINCREMENT | ID |
| input_hash | TEXT UNIQUE NOT NULL | SHA-256 от входа |
| input_text | TEXT | Промпт |
| output_text | TEXT | Ответ LLM |
| model | TEXT | Модель (qwen2.5:7b-instruct) |
| created_at | TIMESTAMP | Дата создания |

**Ключ:** `input_hash = sha256(type_mark + discipline + block)`.

**Очистка:** кэш можно чистить вручную (кнопка в UI) или по TTL
(например, старше 30 дней).

---

## 9. Связи между таблицами

    specifications (1) ─────< (N) vor_documents
                              │
                              │ (1)
                              ↓
                              (N) vor_traceability
                              │
                              │ (N)
                              ↓
                              (1) specifications.parsed_data.items.row_id

    vor_documents (1) ─────< (N) vor_feedback

    references_ — независимая (кэш YAML)

    llm_cache — независимая (кэш LLM)

**Главная связь:** `vor_documents.spec_id → specifications.id`.

**Прослеживаемость:** через `vor_traceability.spec_row_id` к
`row_id` в `specifications.parsed_data`.

---

## 10. Индексы

Для скорости создаём индексы:

    CREATE INDEX idx_specs_code ON specifications(spec_code);
    CREATE INDEX idx_specs_discipline ON specifications(discipline);
    CREATE INDEX idx_vor_spec ON vor_documents(spec_id);
    CREATE INDEX idx_trace_vor ON vor_traceability(vor_id);
    CREATE INDEX idx_trace_spec ON vor_traceability(spec_row_id);
    CREATE INDEX idx_feedback_vor ON vor_feedback(vor_id);
    CREATE INDEX idx_feedback_status ON vor_feedback(status);
    CREATE INDEX idx_refs_type ON references_(ref_type, discipline);
    CREATE INDEX idx_llm_hash ON llm_cache(input_hash);

---

## 11. Полная DDL-схема

    -- specifications
    CREATE TABLE IF NOT EXISTS specifications (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        spec_code TEXT NOT NULL,
        revision TEXT NOT NULL,
        revision_date DATE NOT NULL,
        discipline TEXT NOT NULL,
        source_file TEXT,
        source_hash TEXT,
        parsed_data JSON,
        status TEXT DEFAULT 'draft',
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
        updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
        UNIQUE(spec_code, revision)
    );

    -- vor_documents
    CREATE TABLE IF NOT EXISTS vor_documents (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        spec_id INTEGER NOT NULL,
        vor_code TEXT,
        revision TEXT,
        revision_date DATE,
        output_file TEXT,
        generator_version TEXT,
        metrics JSON,
        status TEXT DEFAULT 'draft',
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
        FOREIGN KEY (spec_id) REFERENCES specifications(id)
    );

    -- vor_traceability
    CREATE TABLE IF NOT EXISTS vor_traceability (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        vor_id INTEGER NOT NULL,
        vor_row INTEGER NOT NULL,
        spec_row_id INTEGER NOT NULL,
        FOREIGN KEY (vor_id) REFERENCES vor_documents(id)
    );

    -- vor_feedback
    CREATE TABLE IF NOT EXISTS vor_feedback (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        vor_id INTEGER NOT NULL,
        issue_text TEXT NOT NULL,
        severity TEXT,
        affected_rows JSON,
        fix_description TEXT,
        status TEXT DEFAULT 'open',
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
        fixed_at TIMESTAMP,
        FOREIGN KEY (vor_id) REFERENCES vor_documents(id)
    );

    -- references_
    CREATE TABLE IF NOT EXISTS references_ (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        ref_type TEXT NOT NULL,
        discipline TEXT,
        key TEXT NOT NULL,
        value TEXT NOT NULL,
        aliases JSON,
        priority INTEGER DEFAULT 0,
        UNIQUE(ref_type, discipline, key)
    );

    -- llm_cache
    CREATE TABLE IF NOT EXISTS llm_cache (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        input_hash TEXT UNIQUE NOT NULL,
        input_text TEXT,
        output_text TEXT,
        model TEXT,
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
    );

---

## 12. Что НЕ делаем

- ❌ Не используем Alembic (избыточно для локального приложения).
- ❌ Не используем PostgreSQL (SQLite достаточно).
- ❌ Не используем ORM без необходимости (начинаем с sqlite3).
- ❌ Не создаём таблицы для справочников — они в YAML.
- ❌ Не храним секреты в БД (только в .env).
- ❌ Не коммитим `data/vor.db` в git.
- ❌ Не используем BLOB для больших данных (файлы — на диске).

---

## 13. Что дальше

- **Этап 1:** реализация `vor/db.py` — создание таблиц, CRUD.
- **Этап 2:** использование БД в UI (сохранение открытых СО, ВОР).
- **Этап 3:** сохранение загруженных СО из SharePoint.
- **Этап 4:** сохранение замечаний.
- **Этап 6:** использование `llm_cache`.

---

## 14. Ссылки

- ARCHITECTURE.md — архитектура.
- API.md — интерфейсы.
- RULES.md — правила кода.
- TASKS.md — статус.
- ТЗ — техническое задание.

---

**Конец DATABASE.md.**
