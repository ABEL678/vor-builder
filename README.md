# vor-builder

Независимое Python-приложение для автоматизированного формирования
**ведомостей объёмов работ (ВОР)** из **спецификаций оборудования (СО)**
рабочей документации.

Проект: **20139**, заказчик — **АТП ТЛП**.

---

## Что делает

Приложение берёт спецификацию оборудования (СО) из рабочей документации
и формирует ведомость объёмов работ (ВОР) по форме заказчика:

1. Парсит СО из файла Excel (`.xlsx/.xlsm`) или получает их из СОД
   (Стрим-кад) через REST API; синхронизация Витрокад (SharePoint)
   отключена в UI до появления кредов.
2. Нормализует данные (диаметры, материалы, единицы измерения).
3. Классифицирует позиции по дисциплинам, блокам, типам работ.
4. Группирует схожие позиции по правилам инструкции заказчика.
5. Генерирует наименования работ (шаблоны; гибрид с LLM компании —
   через REST API, когда СОД передаёт настройки ИИ компании).
6. Валидирует результат.
7. Экспортирует ВОР в Excel по шаблону заказчика.

---

## Ключевые особенности

- **Полностью независимое приложение** — без внешних зависимостей
  от других проектов.
- **LLM компании (СОД)** — настройки ИИ компании (OpenAI-совместимый
  провайдер) передаются в запросе генерации; ключ не хранится на диске.
  Локальная Ollama остаётся опцией CLI/REST без `llm_*`.
- **Долгоживущее состояние** — открыл СО, отредактировал, сгенерировал
  ВОР, вернулся — данные на месте.
- **Прослеживаемость** — каждая позиция ВОР ссылается на позицию СО.
- **Поэтапность** — сначала шаблоны (80% покрытия), потом LLM (95%+).

---

## Стек

| Слой | Технология |
|------|-----------|
| Язык | Python 3.14+ |
| UI | NiceGUI 2.x |
| БД | SQLite |
| Excel | pandas + openpyxl |
| Валидация | pydantic 2.x |
| Морфология | pymorphy3 |
| Шаблоны | Jinja2 |
| HTTP | httpx |
| Логирование | loguru |
| LLM (этап 2) | Ollama + Qwen2.5-7B |
| Тесты | pytest |
| Линтер | ruff |

---

## Структура проекта

    vor-builder/
    ├── app.py                     # Точка входа NiceGUI (будет создан)
    ├── main.py                    # CLI (будет создан)
    ├── requirements.txt
    ├── .env.example               # Пример конфигурации
    ├── .gitignore
    ├── README.md
    ├── AGENTS.md                  # Правила для ИИ-агентов
    ├── HANDOFF.md                 # Эстафета между сессиями
    ├── data/                      # Данные (не в git)
    │   ├── input/                 # Входные СО
    │   └── output/                # Готовые ВОР
    ├── docs/
    │   ├── Дорожная_карта_1.1.md
    │   ├── ТЗ_1.1.md
    │   ├── backlog.md
    │   ├── feedback/              # Реестр замечаний
    │   │   └── issues.yaml
    │   └── context/               # AI-контекст (в git)
    │       ├── CONTEXT.md
    │       ├── ARCHITECTURE.md
    │       ├── DATABASE.md
    │       ├── API.md
    │       ├── RULES.md
    │       ├── TASKS.md
    │       └── README.md
    ├── logs/                      # Логи (не в git)
    ├── tests/                     # Тесты
    └── vor/                       # Основной пакет
        ├── __init__.py
        ├── config.py              # Настройки
        ├── models.py              # Pydantic-модели
        ├── db/                    # Работа с SQLite (пакет: core, schema, specs, vors, feedback, cache)
        ├── spec_parser/           # Парсер СО (пакет: parser, columns, sections, items, meta, excel, rooms, constants)
        ├── services/              # Сервисный слой для UI (specs, vors, generation, validation, feedback)
        ├── normalizer.py          # Нормализатор
        ├── classifier.py          # Классификатор
        ├── grouper.py             # Группировщик
        ├── validator.py           # Валидатор
        ├── enricher.py            # Обогатитель
        ├── excel_builder.py       # Сборщик Excel
        ├── pipeline.py            # Оркестратор
        ├── name_generator/        # Генераторы наименований
        │   ├── __init__.py
        │   ├── base.py
        │   ├── template.py
        │   ├── hybrid.py
        │   └── llm_client.py
        ├── sharepoint/            # Клиент SharePoint (Витрокад)
        │   ├── __init__.py
        │   ├── client.py
        │   ├── models.py
        │   └── sync.py
        ├── utils/                 # Утилиты
        │   ├── __init__.py
        │   ├── text.py
        │   ├── dates.py
        │   └── logging.py
        ├── references/            # YAML-справочники
        │   ├── materials.yaml
        │   ├── diameters.yaml
        │   ├── units.yaml
        │   ├── blocks/
        │   ├── templates/
        │   └── validators/
        └── ui/                    # NiceGUI-страницы
            ├── __init__.py
            ├── specs.py
            ├── generation.py
            ├── validation.py
            └── feedback.py

---

## Установка

### 1. Клонировать репозиторий

    git clone https://github.com/ABEL678/vor-builder.git
    cd vor-builder

### 2. Создать виртуальное окружение

    python -m venv .venv
    .venv\Scripts\activate

### 3. Установить зависимости

    .venv\Scripts\python.exe -m pip install -r requirements.txt

### 4. Настроить конфигурацию

    copy .env.example .env

Открыть `.env` и заполнить:

- `SHAREPOINT_URL`, `SHAREPOINT_USERNAME`, `SHAREPOINT_PASSWORD` —
  доступ к Витрокад (в UI отключён до появления кредов; `SHAREPOINT_ENABLED`).
- `APP_HOST`, `APP_PORT`, `STORAGE_SECRET` — запуск NiceGUI на сервере
  (по умолчанию `localhost`, `8080`, `dev-secret`).
- `VOR_BUILDER_API_TOKEN` — shared-токен REST API (пусто — API закрыт).
- Остальные параметры — по необходимости.

---

## Запуск

### CLI (этап 1)

    python main.py generate --spec data/input/СО_ВК.xlsx --discipline ВК

### Загрузка из SharePoint (этап 3)

    python main.py load --discipline ВК

### UI (этап 2)

    python app.py

NiceGUI откроет браузер на `http://localhost:8080`
(на сервере — `APP_HOST=127.0.0.1`, `APP_PORT=8080`, `STORAGE_SECRET` из `.env`).

### REST API (интеграция с СОД)

Служит тем же приложением `app.py` (маршруты — `vor/api_rest.py`):

- `GET /api/v1/health` — health-проверка (нужен токен);
- `POST /api/v1/generations` — СО → ВОР: `multipart/form-data` с файлом
  `spec` (.xlsx) или `application/json` с `spec_path` в `data/input/`;
  обязательное поле `discipline`; опционально `generator_type=hybrid` и
  настройки LLM компании `llm_base_url`/`llm_model`/`llm_api_key`
  (`llm_provider=openai_compatible`, передаются только вместе). Повторная
  генерация той же СО заменяет прежнюю ВОР (одна ВОР на спецификацию);
- `GET /api/v1/generations/{vor_id}/file` — скачать xlsx ВОР (для
  передачи в документы СОД).

Аутентификация — заголовок `Authorization: Bearer <токен>` или
`X-Vor-Token`, токен из env `VOR_BUILDER_API_TOKEN`. Подробно —
`docs/context/API.md`; деплой на сервере — `deploy/DEPLOY.md`.

---

## Тесты

    pytest tests/ -v

---

## Разработка

### Линтер

    ruff check vor/

### Форматирование

    black vor/ tests/
    isort vor/ tests/

### Работа с git

    git status
    git add .
    git commit -m "feat: ..."
    git push

---

## Этапы разработки

- **Этап 0.** Подготовка репозитория (текущий).
- **Этап 1.** Ядро без LLM (парсер, нормализатор, классификатор,
  группировщик, генератор, валидатор, обогатитель, сборщик Excel).
- **Этап 2.** UI на NiceGUI (4 вкладки, AG Grid, долгоживущее состояние).
- **Этап 3.** Интеграция с Витрокад (свой клиент SharePoint).
- **Этап 4.** Пилот на ВК (первая готовая ВОР).
- **Этап 5.** Масштабирование на все дисциплины.
- **Этап 6.** Локальный LLM (Ollama + Qwen2.5); в проде вместо него —
  LLM компании СОД через REST API (`company_llm.py`), галочка Ollama
  в UI скрыта.
- **Этап 7.** Fine-tune LLM (опционально).

---

## Документация

- `docs/Дорожная_карта_1.1.md` — стратегия проекта.
- `docs/ТЗ_1.1.md` — техническое задание.
- `docs/context/` — контекст для ИИ-агентов и разработчиков.
- `AGENTS.md` — правила для ИИ.
- `HANDOFF.md` — эстафета между сессиями.

---

## Лицензия

Внутренний проект АТП ТЛП. Не для распространения.

---

## Контакты

- **Автор:** ГИП, руководитель разработки
- **GitHub:** https://github.com/ABEL678/vor-builder
