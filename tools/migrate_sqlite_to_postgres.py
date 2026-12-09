import argparse
import asyncio
import sqlite3
from contextlib import closing
from pathlib import Path

from psycopg import AsyncConnection

from backend.database import DB_PATH, init_db, postgres_url


async def migrate(source: Path, url: str) -> None:
    columns = "id, name, level, class_name, data, archived, created_at, updated_at"
    with closing(sqlite3.connect(f"{source.resolve().as_uri()}?mode=ro", uri=True)) as db:
        rows = db.execute(f"SELECT {columns} FROM characters").fetchall()

    await init_db()
    async with await AsyncConnection.connect(url) as db:
        async with db.cursor() as cursor:
            await cursor.executemany(
                f"INSERT INTO characters ({columns}) VALUES (%s, %s, %s, %s, %s, %s, %s, %s) "
                "ON CONFLICT (id) DO NOTHING",
                rows,
            )
            imported = cursor.rowcount if rows else 0

    print(f"Fichas importadas: {imported}. IDs já existentes: {len(rows) - imported}.")


def main() -> None:
    parser = argparse.ArgumentParser(description="Copia as fichas do SQLite para o PostgreSQL.")
    parser.add_argument("--source", type=Path, default=DB_PATH, help="Arquivo SQLite de origem.")
    args = parser.parse_args()
    url = postgres_url()
    if not url:
        parser.error("Configure DATABASE_URL ou POSTGRES_URL para o banco de destino.")
    if not args.source.is_file():
        parser.error("O arquivo SQLite de origem não foi encontrado.")
    with asyncio.Runner(loop_factory=asyncio.SelectorEventLoop) as runner:
        runner.run(migrate(args.source, url))


if __name__ == "__main__":
    main()
