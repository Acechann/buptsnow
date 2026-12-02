import sqlite3
from contextlib import closing
from pathlib import Path
from uuid import uuid4

import pytest

from backend.database import connect, count_visible, create, initialize


def test_wal_constraints_and_reinitialization(tmp_path):
    path = tmp_path / 'winter.db'
    initialize(path)
    with closing(connect(path)) as db:
        assert db.execute('PRAGMA journal_mode').fetchone()[0] == 'wal'
        item, inserted, _ = create(db, str(uuid4()), (0, 0, 0, 0, 0, 1))
        assert inserted
        with pytest.raises(sqlite3.IntegrityError):
            create(db, str(uuid4()), (10, 0, 0, 0, 0, 1))
        assert not db.in_transaction
        assert count_visible(db) == 1
    initialize(path)
    with closing(connect(path)) as db:
        assert count_visible(db) == 1
        assert db.execute('SELECT id FROM snowflakes').fetchone()[0] == item['id']


@pytest.mark.parametrize('version, has_custom_color', [(0, False), (0, True), (1, True)])
def test_legacy_upgrade_preserves_records_and_sequence(tmp_path, version, has_custom_color):
    path = tmp_path / 'legacy.db'
    schema = (Path(__file__).resolve().parents[1] / 'backend' / 'schema.sql').read_text(encoding='utf-8')
    schema = schema.replace('shape BETWEEN 0 AND 9', 'shape BETWEEN 0 AND 5')
    if version == 0:
        schema = schema.replace('decoration BETWEEN 0 AND 8', 'decoration BETWEEN 0 AND 4')
    if not has_custom_color:
        schema = schema.split(',\n    custom_rgb', 1)[0] + ');' + schema.split(';', 1)[1]
    columns = ', custom_rgb' if has_custom_color else ''
    color = ', 1193046' if has_custom_color else ''
    token = str(uuid4())
    with closing(connect(path)) as db:
        db.executescript(schema)
        db.execute(f'PRAGMA user_version = {version}')
        db.execute(
            'INSERT INTO snowflakes (id, submission_id, shape, color, decoration, rotation, seed, '
            f"renderer_version, created_at, is_visible{columns}) VALUES (3, ?, 0, 0, 4, 0, 1, 1, "
            f"'2026-11-27T00:00:00Z', 0{color})",
            (token,),
        )
        db.execute("UPDATE sqlite_sequence SET seq = 10 WHERE name = 'snowflakes'")

    initialize(path)
    initialize(path)
    with closing(connect(path)) as db:
        old = db.execute('SELECT * FROM snowflakes').fetchone()
        assert (old['id'], old['submission_id'], old['decoration'], old['is_visible']) == (3, token, 4, 0)
        assert old['custom_rgb'] == (0x123456 if has_custom_color else None)
        new, inserted, _ = create(db, str(uuid4()), (9, 0, 8, 0, 1, 1))
        assert inserted and new['id'] == 11 and new['shape'] == 9 and new['decoration'] == 8
        assert db.execute('PRAGMA quick_check').fetchone()[0] == 'ok'

