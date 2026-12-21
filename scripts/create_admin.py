from __future__ import annotations

import re
import sqlite3
import time
from getpass import getpass

from config import Settings
from database import open_connection
from werkzeug.security import generate_password_hash


USERNAME = re.compile(r"^[A-Za-z0-9._-]{3,64}$")


def main() -> int:
    settings = Settings.load()
    settings.validate_production()
    username = input("Логин администратора: ").strip()
    if not USERNAME.fullmatch(username):
        print("Логин должен содержать от 3 до 64 латинских букв, цифр, точек, дефисов или подчёркиваний.")
        return 1
    password = getpass("Пароль (не менее 12 символов): ")
    confirmation = getpass("Повторите пароль: ")
    if len(password) < 12 or len(password) > 256:
        print("Пароль должен содержать от 12 до 256 символов.")
        return 1
    if password != confirmation:
        print("Пароли не совпадают.")
        return 1
    now = time.time_ns() // 1_000_000_000
    password_hash = generate_password_hash(password, method="scrypt")
    try:
        with open_connection(settings.database_path) as connection:
            connection.execute(
                "INSERT INTO admin_users(username, password_hash, is_active, created_at, updated_at) "
                "VALUES (?, ?, 1, ?, ?)",
                (username, password_hash, now, now),
            )
    except sqlite3.IntegrityError:
        print("Активный администратор с таким логином уже существует.")
        return 1
    except sqlite3.OperationalError:
        print("База данных недоступна. Сначала выполните uv run python scripts/migrate.py.")
        return 1
    print(f"Администратор {username} создан.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
