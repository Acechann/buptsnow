import csv
import io
import json
import os
import sqlite3
import subprocess
import sys
from contextlib import closing
from uuid import uuid4

from backend.database import connect, create


def test_admin_and_backup(tmp_path):
    path = tmp_path / 'original.db'
    backup = tmp_path / 'backup.db'
    environment = os.environ | {'DATABASE_PATH': str(path)}

    def run(module, *args, check=True):
        return subprocess.run([sys.executable, '-m', f'scripts.{module}', *args],
                              env=environment, check=check, capture_output=True, text=True)

    run('init_db')
    with closing(connect(path)) as db:
        item, _, _ = create(db, str(uuid4()), (0, 1, 2, 23, 123, 1))
    key = str(item['id'])
    assert run('manage', 'count').stdout.strip() == '1'
    assert run('manage', 'hide', key, check=False).returncode != 0
    assert json.loads(run('manage', 'show', key).stdout)['is_visible'] == 1
    run('manage', 'hide', key, '--yes')
    assert run('manage', 'count').stdout.strip() == '0'
    output = run('manage', 'export', '--format', 'csv').stdout
    assert list(csv.DictReader(io.StringIO(output)))[0]['is_visible'] == '0'
    assert 'submission_id' not in json.loads(run('manage', 'export').stdout)[0]
    run('backup', str(backup))
    run('manage', 'restore', key, '--yes')
    assert run('manage', 'count').stdout.strip() == '1'
    assert run('backup', str(backup), check=False).returncode != 0
    with closing(sqlite3.connect(backup)) as snapshot:
        assert snapshot.execute('PRAGMA quick_check').fetchone()[0] == 'ok'
        assert snapshot.execute('SELECT is_visible FROM snowflakes').fetchone()[0] == 0

