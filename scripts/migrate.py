from __future__ import annotations

from backend.db_migrations import migrate_database
from config import Settings


def main() -> int:
    settings = Settings.load()
    settings.validate_production()
    try:
        applied = migrate_database(settings.database_path)
    except Exception as error:
        print(f"Миграция остановлена: {error}")
        return 1
    if applied:
        print("Применены миграции: " + ", ".join(applied))
    else:
        print("Новых миграций нет")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
