import json
import os
from contextlib import asynccontextmanager
from pathlib import Path
from datetime import datetime, timezone
from urllib.parse import unquote_plus, urlsplit, urlunsplit

import aiosqlite

DB_PATH = Path(__file__).resolve().parents[1] / "data" / "rpg.db"


def postgres_url() -> str | None:
    url = os.getenv("DATABASE_URL") or os.getenv("POSTGRES_URL")
    if not url or not url.startswith(("postgres://", "postgresql://")):
        return url

    parts = urlsplit(url)
    # Supabase adds a client-specific marker that libpq does not recognize.
    query = "&".join(
        option for option in parts.query.split("&")
        if unquote_plus(option.partition("=")[0]) != "supa"
    )
    return urlunsplit(parts._replace(query=query))


@asynccontextmanager
async def _connect():
    url = postgres_url()
    if url:
        from psycopg import AsyncConnection
        from psycopg.rows import dict_row

        async with await AsyncConnection.connect(url, row_factory=dict_row) as db:
            yield db
        return

    if os.getenv("VERCEL") == "1":
        raise RuntimeError("Configure DATABASE_URL ou POSTGRES_URL na Vercel.")

    async with aiosqlite.connect(DB_PATH) as db:
        db.row_factory = aiosqlite.Row
        yield db
        await db.commit()


async def _execute(db, sql, params=()):
    if not isinstance(db, aiosqlite.Connection):
        sql = sql.replace("?", "%s")
    return await db.execute(sql, params)


async def init_db() -> None:
    if not postgres_url() and os.getenv("VERCEL") != "1":
        DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    async with _connect() as db:
        if not isinstance(db, aiosqlite.Connection):
            await db.execute("SELECT pg_advisory_xact_lock(74020101)")
        await db.execute("""
            CREATE TABLE IF NOT EXISTS characters (
                id TEXT PRIMARY KEY,
                name TEXT NOT NULL,
                level INTEGER NOT NULL DEFAULT 1,
                class_name TEXT NOT NULL DEFAULT '',
                data TEXT NOT NULL,
                archived INTEGER NOT NULL DEFAULT 0,
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL
            )
        """)


async def list_characters() -> list[dict]:
    async with _connect() as db:
        cursor = await db.execute(
            "SELECT id, name, level, class_name, created_at, updated_at "
            "FROM characters WHERE archived = 0 ORDER BY updated_at DESC"
        )
        return [dict(row) for row in await cursor.fetchall()]


async def get_character(char_id: str) -> dict | None:
    async with _connect() as db:
        cursor = await _execute(db, "SELECT data FROM characters WHERE id = ?", (char_id,))
        row = await cursor.fetchone()
        return json.loads(row["data"]) if row else None


async def save_character(char_data: dict) -> dict:
    now = datetime.now(timezone.utc).isoformat()
    char_data = dict(char_data)
    char_data["updated_at"] = now
    data_json = json.dumps(char_data, ensure_ascii=False)

    async with _connect() as db:
        await _execute(db, """
            INSERT INTO characters (id, name, level, class_name, data, archived, created_at, updated_at)
            VALUES (?, ?, ?, ?, ?, 0, ?, ?)
            ON CONFLICT(id) DO UPDATE SET
                name = excluded.name,
                level = excluded.level,
                class_name = excluded.class_name,
                data = excluded.data,
                updated_at = excluded.updated_at
        """, (
            char_data["id"],
            char_data.get("name", "Personagem"),
            int(char_data.get("level", 1)),
            char_data.get("class_name", ""),
            data_json,
            now,
            now,
        ))

    return char_data


async def create_character(name: str) -> dict:
    from backend.rules import create_default_character
    char = create_default_character(name)
    return await save_character(char)


async def archive_character(char_id: str) -> None:
    async with _connect() as db:
        await _execute(db, "UPDATE characters SET archived = 1 WHERE id = ?", (char_id,))
