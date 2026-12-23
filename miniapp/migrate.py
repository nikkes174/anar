from __future__ import annotations

import asyncio
import hashlib
import re
from pathlib import Path

import asyncpg

from miniapp.config import CoreSettings


MIGRATIONS_DIR = Path(__file__).resolve().parent / "migrations"
MIGRATION_NAME = re.compile(r"^(\d{3})_[a-z0-9_]+\.sql$")


def _dsn(database_url: str) -> str:
    if database_url.startswith("postgresql+asyncpg://"):
        return database_url.replace("postgresql+asyncpg://", "postgresql://", 1)
    if database_url.startswith("postgresql://"):
        return database_url
    raise ValueError("Миграции требуют PostgreSQL URL")


def migration_files(directory: Path = MIGRATIONS_DIR) -> list[Path]:
    found: list[tuple[int, Path]] = []
    for path in directory.iterdir():
        match = MIGRATION_NAME.fullmatch(path.name)
        if match and path.is_file():
            found.append((int(match.group(1)), path))
    found.sort(key=lambda item: item[0])
    versions = [version for version, _ in found]
    if len(versions) != len(set(versions)):
        raise ValueError("Обнаружены повторяющиеся версии SQL-миграций")
    return [path for _, path in found]


async def apply_migrations(database_url: str, directory: Path = MIGRATIONS_DIR) -> list[str]:
    files = migration_files(directory)
    connection = await asyncpg.connect(_dsn(database_url), command_timeout=60)
    applied: list[str] = []
    try:
        await connection.execute("SELECT pg_advisory_lock(hashtextextended($1, 0))", "anar-miniapp-migrations")
        await connection.execute(
            "CREATE TABLE IF NOT EXISTS schema_migrations ("
            "name TEXT PRIMARY KEY, checksum CHAR(64) NOT NULL, applied_at TIMESTAMPTZ NOT NULL DEFAULT now())"
        )
        rows = await connection.fetch("SELECT name, checksum FROM schema_migrations")
        existing = {row["name"]: row["checksum"].strip() for row in rows}
        known = {path.name for path in files}
        missing_files = set(existing) - known
        if missing_files:
            raise RuntimeError("В БД есть миграции без файлов: " + ", ".join(sorted(missing_files)))

        for path in files:
            content = path.read_bytes()
            checksum = hashlib.sha256(content).hexdigest()
            prior = existing.get(path.name)
            if prior is not None:
                if prior != checksum:
                    raise RuntimeError(f"Checksum уже применённой миграции изменился: {path.name}")
                continue
            async with connection.transaction():
                await connection.execute(content.decode("utf-8"))
                await connection.execute(
                    "INSERT INTO schema_migrations (name, checksum) VALUES ($1, $2)",
                    path.name,
                    checksum,
                )
            applied.append(path.name)
    finally:
        try:
            await connection.execute("SELECT pg_advisory_unlock(hashtextextended($1, 0))", "anar-miniapp-migrations")
        finally:
            await connection.close()
    return applied


async def main() -> int:
    settings = CoreSettings.load()
    if not settings.database_url:
        raise SystemExit("MINIAPP_DATABASE_URL не настроен")
    for name in await apply_migrations(settings.database_url):
        print(f"Применена миграция {name}")
    print("Миграции PostgreSQL актуальны")
    return 0


if __name__ == "__main__":
    asyncio.run(main())
