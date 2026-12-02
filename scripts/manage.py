import argparse
import csv
import json
import sys
from contextlib import closing

from backend.config import database_path
from backend.database import COLUMNS, PUBLIC, connect, count_visible


def main():
    parser = argparse.ArgumentParser(description='Manage submitted snowflakes.')
    commands = parser.add_subparsers(dest='command', required=True)
    commands.add_parser('count')
    for name in ('show', 'hide', 'restore'):
        item = commands.add_parser(name)
        item.add_argument('id', type=int)
        if name != 'show':
            item.add_argument('--yes', action='store_true', help='confirm change to this work')
    export = commands.add_parser('export')
    export.add_argument('--format', choices=['csv', 'json'], default='json')
    args = parser.parse_args()
    path = database_path()
    if not path.is_file():
        parser.error('database does not exist, run scripts.init_db first')
    with closing(connect(path)) as db:
        if args.command == 'count':
            print(count_visible(db))
        elif args.command == 'export':
            rows = db.execute(f'SELECT {COLUMNS}, is_visible FROM snowflakes ORDER BY id')
            if args.format == 'csv':
                writer = csv.writer(sys.stdout, lineterminator='\n')
                writer.writerow((*PUBLIC, 'is_visible'))
                writer.writerows(rows)
            else:
                print(json.dumps([dict(row) for row in rows], indent=2))
        elif args.command == 'show':
            row = db.execute(f'SELECT {COLUMNS}, is_visible FROM snowflakes WHERE id = ?', (args.id,)).fetchone()
            if not row:
                parser.error('snowflake not found')
            print(json.dumps(dict(row), indent=2))
        else:
            if not args.yes:
                parser.error('review the work ID and pass --yes to confirm')
            result = db.execute('UPDATE snowflakes SET is_visible = ? WHERE id = ?', (int(args.command == 'restore'), args.id))
            if not result.rowcount:
                parser.error('snowflake not found')
            print(f'{args.command}: {args.id}')


if __name__ == '__main__':
    main()

