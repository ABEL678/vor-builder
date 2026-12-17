#!/usr/bin/env python3
"""CLI-точка входа vor-builder.

Генерация ведомостей объёмов работ (ВОР) из спецификаций оборудования (СО).

Примеры:

    python main.py generate --spec data/input/СО_ВК.xlsx --discipline ВК
    python main.py validate --spec data/input/СО_ВК.xlsx --discipline ВК
    python main.py load --discipline ВК
    python main.py list
    python main.py version
"""

from __future__ import annotations

import argparse
import contextlib
import sys
from datetime import date

from loguru import logger

from vor.config import PROJECT_ROOT
from vor.db import Database
from vor.exceptions import SharePointError, VorBuilderError
from vor.pipeline import generate_vor
from vor.services.sharepoint import load_from_sharepoint

# ====================================================================
# КОНСТАНТЫ
# ====================================================================

VERSION = "0.1.0"
GENERATOR_VERSION = "template-v1.0"
DEFAULT_DB_PATH = PROJECT_ROOT / "data" / "vor.db"


# ====================================================================
# УТИЛИТЫ
# ====================================================================


def _setup_logging(verbose: bool) -> None:
    """Настроить loguru.

    Args:
        verbose: Если True — уровень DEBUG, иначе INFO.
    """
    level = "DEBUG" if verbose else "INFO"
    logger.remove()
    logger.add(sys.stderr, level=level, format="{level} | {message}")


def _exit_with_error(message: str, code: int = 1) -> None:
    """Вывести ошибку и завершиться.

    Args:
        message: Текст ошибки.
        code: Код возврата.
    """
    logger.error(message)
    sys.exit(code)


# ====================================================================
# КОМАНДЫ
# ====================================================================


def cmd_generate(args: argparse.Namespace) -> int:
    """Команда generate — сгенерировать ВОР по СО.

    Args:
        args: Парсинг аргументов argparse.

    Returns:
        Код возврата (0 — успех).
    """
    db_path = None if args.no_db else str(DEFAULT_DB_PATH)

    revision_date = None
    if args.date:
        try:
            revision_date = date.fromisoformat(args.date)
        except ValueError:
            _exit_with_error(
                f"Неверный формат --date: {args.date} (ожидается YYYY-MM-DD)",
                code=2,
            )

    try:
        result = generate_vor(
            spec_path=args.spec,
            discipline=args.discipline,
            revision=args.revision or "",
            revision_date=revision_date,
            output_path=args.output,
            generator_type=args.generator,
            db_path=db_path,
        )
    except VorBuilderError as e:
        _exit_with_error(f"Ошибка: {e}", code=2)
    except FileNotFoundError as e:
        _exit_with_error(f"Файл не найден: {e}", code=2)

    logger.info(
        "Результат: {} WorkItem, {} ошибок",
        len(result.work_items),
        len(result.validation_errors),
    )

    print(f"[DONE] Готово: {result.output_path}")  # noqa: T201
    print(f"       WorkItem: {len(result.work_items)}")  # noqa: T201

    if result.validation_errors:
        for err in result.validation_errors:
            print(f"  [{err.severity}] {err.message} — {err.work_name}")  # noqa: T201

    return 0


def cmd_validate(args: argparse.Namespace) -> int:
    """Команда validate — проверка СО через pipeline.

    Генерирует ВОР в памяти (без сохранения), читает ошибки валидации.

    Args:
        args: Парсинг аргументов argparse.

    Returns:
        Код возврата (0 — PASSED, 3 — FAILED).
    """
    try:
        result = generate_vor(
            spec_path=args.spec,
            discipline=args.discipline,
            output_path=None,
            db_path=None,
        )
    except VorBuilderError as e:
        _exit_with_error(f"Ошибка: {e}", code=2)
    except FileNotFoundError as e:
        _exit_with_error(f"Файл не найден: {e}", code=2)

    critical = sum(1 for e in result.validation_errors if e.severity == "critical")
    warning = sum(1 for e in result.validation_errors if e.severity == "warning")
    info = sum(1 for e in result.validation_errors if e.severity == "info")

    if critical > 0:
        for err in result.validation_errors:
            print(f"[{err.severity.upper()}] {err.message}")  # noqa: T201

    print(f"Итого: {critical} critical, {warning} warning, {info} info")  # noqa: T201

    if critical > 0:
        print("[RESULT] FAILED")  # noqa: T201
        return 3

    print("[RESULT] PASSED")  # noqa: T201
    return 0


def cmd_list(args: argparse.Namespace) -> int:
    """Команда list — список загруженных СО.

    Args:
        args: Парсинг аргументов argparse.

    Returns:
        Код возврата (0 — всегда).
    """
    if not DEFAULT_DB_PATH.exists():
        print("База данных не найдена: data/vor.db")  # noqa: T201
        return 0

    try:
        with Database(DEFAULT_DB_PATH) as db:
            specs = db.list_specifications(args.discipline)
    except Exception as e:
        _exit_with_error(f"Ошибка чтения БД: {e}", code=1)

    if not specs:
        print("Спецификации не найдены.")  # noqa: T201
        return 0

    header = (
        f"{'ID':<5} | {'Шифр':<20} | {'Ревизия':<10} | "
        f"{'Дисциплина':<10} | {'Дата':<12}"
    )
    print(header)  # noqa: T201
    print("-" * len(header))  # noqa: T201

    for s in specs:
        rev_date = s.get("revision_date", "")
        if rev_date:
            with contextlib.suppress(ValueError, TypeError):
                rev_date = date.fromisoformat(rev_date).strftime("%d.%m.%Y")
        print(  # noqa: T201
            f"{s['id']:<5} | {s['spec_code']:<20} | {s['revision']:<10} | "
            f"{s['discipline']:<10} | {rev_date:<12}"
        )

    return 0


def cmd_load(args: argparse.Namespace) -> int:
    """Команда load — загрузить СО из Витрокад (SharePoint).

    Args:
        args: Парсинг аргументов argparse.

    Returns:
        Код возврата (0 — успех, 1 — ошибки по отдельным файлам).
    """
    try:
        result = load_from_sharepoint(
            folder=args.folder,
            discipline=args.discipline,
        )
    except SharePointError as e:
        _exit_with_error(f"Ошибка: {e}", code=2)
    except Exception as e:
        _exit_with_error(f"Ошибка загрузки из SharePoint: {e}", code=2)

    print(f"[DONE] Загружено СО: {len(result.spec_ids)}")  # noqa: T201
    for name, spec_id in zip(result.downloaded, result.spec_ids, strict=True):
        print(f"  {name} → spec_id={spec_id}")  # noqa: T201
    if result.skipped:
        print(f"  Пропущено (не .xlsx): {len(result.skipped)}")  # noqa: T201
    if result.errors:
        for name, error in result.errors.items():
            print(f"  [ERROR] {name}: {error}")  # noqa: T201
        return 1
    return 0


def cmd_version(_args: argparse.Namespace) -> int:
    """Команда version — версия приложения.

    Args:
        _args: Аргументы не используются.

    Returns:
        Код возврата (0 — всегда).
    """
    print(f"vor-builder v{VERSION}")  # noqa: T201
    print(f"Python {sys.version.split()[0]}")  # noqa: T201
    print(f"Генератор: {GENERATOR_VERSION}")  # noqa: T201
    return 0


# ====================================================================
# ARGPARSE
# ====================================================================


def build_parser() -> argparse.ArgumentParser:
    """Создать и настроить argparse-парсер.

    Returns:
        Настроенный ArgumentParser.
    """
    parser = argparse.ArgumentParser(
        prog="vor-builder",
        description="Генерация ведомостей объёмов работ из спецификаций оборудования.",
    )
    parser.add_argument(
        "--verbose",
        "-v",
        action="store_true",
        help="Подробный вывод (DEBUG)",
    )

    subparsers = parser.add_subparsers(dest="command", help="Команда")

    # generate
    p_gen = subparsers.add_parser("generate", help="Сгенерировать ВОР по СО")
    p_gen.add_argument("--spec", required=True, help="Путь к СО (xlsx)")
    p_gen.add_argument("--discipline", required=True, help="Дисциплина (ВК, ОВ1, ...)")
    p_gen.add_argument("--output", default=None, help="Путь к выходному файлу")
    p_gen.add_argument(
        "--revision",
        default=None,
        help="Ревизия (напр. РЕВ. 01); по умолчанию — из шапки СО",
    )
    p_gen.add_argument(
        "--date",
        default=None,
        help="Дата ревизии (YYYY-MM-DD); по умолчанию — из шапки СО",
    )
    p_gen.add_argument(
        "--generator",
        default="template",
        choices=["template", "hybrid"],
        help="Тип генератора",
    )
    p_gen.add_argument(
        "--no-db",
        action="store_true",
        help="Не сохранять результаты в БД",
    )

    # validate
    p_val = subparsers.add_parser(
        "validate",
        help="Проверить СО (валидация наименований)",
    )
    p_val.add_argument("--spec", required=True, help="Путь к СО (xlsx)")
    p_val.add_argument("--discipline", required=True, help="Дисциплина")

    # load
    p_load = subparsers.add_parser(
        "load",
        help="Загрузить СО из Витрокада (SharePoint)",
    )
    p_load.add_argument(
        "--discipline",
        default="ВК",
        help="Дисциплина (ВК, ОВ1, ...)",
    )
    p_load.add_argument(
        "--folder",
        default=None,
        help="Папка на сайте SharePoint (по умолчанию — из .env)",
    )

    # list
    p_list = subparsers.add_parser("list", help="Список загруженных СО")
    p_list.add_argument(
        "--discipline",
        default=None,
        help="Фильтр по дисциплине",
    )

    # version
    subparsers.add_parser("version", help="Версия приложения")

    return parser


# ====================================================================
# ТОЧКА ВХОДА
# ====================================================================


def main() -> None:
    """Точка входа CLI."""
    # UTF-8 для Windows console
    sys.stdout.reconfigure(encoding="utf-8")  # type: ignore[attr-defined]

    parser = build_parser()
    args = parser.parse_args()

    if not args.command:
        parser.print_help()
        sys.exit(1)

    _setup_logging(args.verbose)

    commands: dict[str, callable] = {
        "generate": cmd_generate,
        "validate": cmd_validate,
        "load": cmd_load,
        "list": cmd_list,
        "version": cmd_version,
    }

    handler = commands.get(args.command)
    if handler:
        code = handler(args)
        sys.exit(code)


if __name__ == "__main__":
    main()
