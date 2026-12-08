"""Хранение лимита выдачи и сортировки по Telegram user_id."""

import sqlite3
from contextlib import closing
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class Settings:
    limit: int = 5
    order: str = 'api'


class SettingsStore:
    def __init__(self, path: Path) -> None:
        self.path = path

    def connect(self) -> sqlite3.Connection:
        connection = sqlite3.connect(self.path, timeout=2)
        try:
            connection.execute('''
                CREATE TABLE IF NOT EXISTS settings (
                    user_id INTEGER PRIMARY KEY,
                    film_limit INTEGER NOT NULL DEFAULT 5
                        CHECK (film_limit IN (3, 5, 10)),
                    sort_order TEXT NOT NULL DEFAULT 'api'
                        CHECK (sort_order IN ('api', 'year'))
                )
            ''')
        except sqlite3.Error:
            connection.close()
            raise
        return connection

    def get(self, user_id: int) -> Settings:
        with closing(self.connect()) as db:
            row = db.execute(
                'SELECT film_limit, sort_order FROM settings '
                'WHERE user_id = ?',
                (user_id,),
            ).fetchone()
        return Settings(*row) if row else Settings()

    def set(
        self, user_id: int, *, limit: int | None = None,
        order: str | None = None,
    ) -> Settings:
        # Меняем одно поле, сохраняя другое даже при повторном нажатии.
        with closing(self.connect()) as db, db:
            row = db.execute('''
                INSERT INTO settings (user_id, film_limit, sort_order)
                VALUES (?, COALESCE(?, 5), COALESCE(?, 'api'))
                ON CONFLICT(user_id) DO UPDATE SET
                    film_limit = COALESCE(?, film_limit),
                    sort_order = COALESCE(?, sort_order)
                RETURNING film_limit, sort_order
            ''', (user_id, limit, order, limit, order)).fetchone()
        return Settings(*row)
