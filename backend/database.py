import sqlite3
import os
from contextlib import closing
from datetime import datetime, timezone
from pathlib import Path
from time import perf_counter

from .config import RANGES

FIELDS = tuple(RANGES)
PUBLIC = ('id', *FIELDS, 'created_at', 'custom_rgb')
COLUMNS = ', '.join(PUBLIC)
VISIBLE = 'is_visible = 1'
SCHEMA_VERSION = 2


def connect(path):
    timeout = int(os.getenv('SQLITE_BUSY_TIMEOUT', '5000'))
    db = sqlite3.connect(path, timeout=timeout / 1000, isolation_level=None)
    db.row_factory = sqlite3.Row
    return db


def initialize(path):
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    table_sql, index_sql = Path(__file__).with_name('schema.sql').read_text(encoding='utf-8').split(';', 1)
    with closing(connect(path)) as db:
        db.execute('PRAGMA journal_mode = WAL')
        db.execute('BEGIN IMMEDIATE')
        with db:
            version = db.execute('PRAGMA user_version').fetchone()[0]
            if version == SCHEMA_VERSION:
                return
            if version > SCHEMA_VERSION:
                raise RuntimeError('Database schema is newer than this application')

            columns = db.execute('PRAGMA table_info(snowflakes)').fetchall()
            if columns:
                # SQLite requires a table rebuild to expand the shape and decoration CHECK constraints.
                db.execute('ALTER TABLE snowflakes RENAME TO snowflakes_legacy')
            db.execute(table_sql)
            if columns:
                migrate_legacy_works(db, {column['name'] for column in columns})
            db.execute(index_sql)
            db.execute(f'PRAGMA user_version = {SCHEMA_VERSION}')


def migrate_legacy_works(db, columns):
    names = ('id', 'submission_id', *FIELDS, 'created_at', 'is_visible', 'custom_rgb')
    source = ', '.join(name if name in columns else 'NULL' for name in names)
    db.execute(f"INSERT INTO snowflakes ({', '.join(names)}) SELECT {source} FROM snowflakes_legacy")
    sequence = db.execute("SELECT seq FROM sqlite_sequence WHERE name = 'snowflakes_legacy'").fetchone()
    if sequence:
        updated = db.execute("UPDATE sqlite_sequence SET seq = max(seq, ?) WHERE name = 'snowflakes'", (sequence[0],))
        if not updated.rowcount:
            db.execute("INSERT INTO sqlite_sequence (name, seq) VALUES ('snowflakes', ?)", (sequence[0],))
    db.execute('DROP TABLE snowflakes_legacy')


def create(db, submission_id, values, custom_rgb=None):
    started = perf_counter()
    db.execute('BEGIN IMMEDIATE')
    lock_ms = (perf_counter() - started) * 1000
    with db:
        row = db.execute(
            f'SELECT {COLUMNS} FROM snowflakes WHERE submission_id = ?', (submission_id,)
        ).fetchone()
        if row is not None:
            match = tuple(row[key] for key in FIELDS) == values and row['custom_rgb'] == custom_rgb
            return dict(row) if match else None, False, lock_ms

        created_at = datetime.now(timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ')
        result = db.execute(
            f"INSERT INTO snowflakes (submission_id, {', '.join(FIELDS)}, created_at, custom_rgb) "
            "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (submission_id, *values, created_at, custom_rgb),
        )
        return dict(zip(PUBLIC, (result.lastrowid, *values, created_at, custom_rgb))), True, lock_ms


def count_visible(db):
    return db.execute(f'SELECT COUNT(*) FROM snowflakes WHERE {VISIBLE}').fetchone()[0]
