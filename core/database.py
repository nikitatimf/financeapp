from peewee import SqliteDatabase
from utils.paths import get_db_path


db = SqliteDatabase(
    str(get_db_path()),
    pragmas={
        "foreign_keys": 1,
        "journal_mode": "wal",
    },
)

def init_database() -> None:
    from core.models import Account, Category, Counterparty, Item, ItemGroup, Transaction

    db.connect(reuse_if_open=True)
    db.create_tables([Account, Counterparty, Category, Transaction, ItemGroup, Item])
    _migrate_transactions()


def _migrate_transactions() -> None:
    """Добавляет новые колонки в существующую таблицу transactions."""
    cursor = db.execute_sql("PRAGMA table_info(transactions)")
    existing = {row[1] for row in cursor.fetchall()}
    if "item_id" not in existing:
        db.execute_sql(
            "ALTER TABLE transactions ADD COLUMN item_id INTEGER REFERENCES items(id)"
        )
    if "quantity" not in existing:
        db.execute_sql("ALTER TABLE transactions ADD COLUMN quantity NUMERIC")

def close_database() -> None:
    if not db.is_closed():
        db.close()