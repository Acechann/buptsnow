import argparse
import os
import sqlite3
from contextlib import closing
from pathlib import Path

from backend.config import FRONTEND, database_path


def main():
    parser = argparse.ArgumentParser(description='Create a consistent SQLite snapshot.')
    parser.add_argument('destination', type=Path)
    args = parser.parse_args()
    source = database_path()
    dest = args.destination.resolve()
    if not source.is_file():
        parser.error('source database does not exist')
    if dest.is_relative_to(FRONTEND.resolve()) or dest in (source, Path(f'{source}-wal'), Path(f'{source}-shm')):
        parser.error('unsafe destination')
    try:
        fd = os.open(dest, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    except OSError as error:
        parser.error(str(error))
    os.close(fd)
    try:
        with closing(sqlite3.connect(source.as_uri() + '?mode=ro', uri=True)) as origin, closing(sqlite3.connect(dest)) as target:
            origin.backup(target)
            status = target.execute('PRAGMA quick_check').fetchone()[0]
            if status != 'ok':
                raise RuntimeError(status)
    except BaseException:
        dest.unlink(missing_ok=True)
        raise
    print(dest)


if __name__ == '__main__':
    main()

