"""Benchmark a dedicated test server and optionally prepare an isolated fixture database."""
import argparse
import json
import math
import os
import sqlite3
import statistics
import threading
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from pathlib import Path
from time import perf_counter
from urllib.error import HTTPError, URLError
from urllib.parse import urlsplit
from urllib.request import ProxyHandler, build_opener, Request
from uuid import uuid4

from backend.config import database_path
from backend.database import connect, count_visible, initialize


def parameters(seed):
    return dict(shape=seed % 6, color=seed % 7, decoration=seed % 5,
                rotation=seed % 360, seed=seed, renderer_version=1)


def seed_database(path, count):
    if os.getenv('APP_ENV') == 'production' or path.exists():
        raise ValueError('seeding requires a new test database outside production')
    initialize(path)
    with closing(connect(path)) as db, db:
        db.execute('BEGIN IMMEDIATE')
        db.executemany(
            'INSERT INTO snowflakes (submission_id, shape, color, decoration, rotation, seed, '
            'renderer_version, created_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?)',
            ((str(uuid4()), *parameters(i).values(), '2026-12-07T06:30:00Z') for i in range(count)),
        )


def benchmark(args):
    destination = urlsplit(args.url)
    if (destination.scheme not in ('http', 'https') or not destination.hostname
            or destination.path not in ('', '/') or destination.username or destination.query or destination.fragment):
        raise ValueError('use an HTTP(S) base URL')
    if destination.hostname not in ('localhost', '127.0.0.1', '::1') and not args.authorized_target:
        raise ValueError('confirm authorization for the remote test environment with --authorized-target')
    base = args.url.rstrip('/')
    local = threading.local()

    def send(index):
        write = args.mode == 'write' or (args.mode == 'mixed' and index % 4 == 0)
        body = None
        path = ('/api/snowflakes?mode=random&limit=40' if index % 2 else '/api/stats')
        if write:
            path = '/api/snowflakes'
            body = json.dumps(dict(submission_id=str(uuid4()), **parameters(index))).encode()
        request = Request(base + path, data=body, headers={'Content-Type': 'application/json'} if write else {})
        if not hasattr(local, 'opener'):
            local.opener = build_opener(ProxyHandler({}))
        started = perf_counter()
        lock_ms = None
        try:
            with local.opener.open(request, timeout=args.timeout) as response:
                data = json.load(response)
                status = str(response.status) if data.get('success') is True else 'invalid_response'
                timing = response.headers.get('Server-Timing', '')
                if timing.startswith('sqlite-write-lock;dur='):
                    lock_ms = float(timing.split('=', 1)[1])
        except HTTPError as error:
            with error:
                try:
                    code = json.load(error).get('error', {}).get('code')
                except (ValueError, AttributeError):
                    code = None
                status = f'{error.code}/{code}' if code else str(error.code)
        except (OSError, URLError, ValueError):
            status = 'network_or_response_error'
        return ((perf_counter() - started) * 1000, status, write, lock_ms)

    process_samples = []
    stop = threading.Event()
    watcher = None
    if args.server_pid:
        import psutil
        root = psutil.Process(args.server_pid)

        def monitor():
            previous = {}
            while not stop.is_set():
                cpu = 0.0
                rss = 0
                current = {}
                for candidate in [root, *root.children(recursive=True)]:
                    process = previous.get(candidate.pid, candidate)
                    try:
                        cpu += process.cpu_percent(None)
                        rss += process.memory_info().rss
                        current[process.pid] = process
                    except psutil.NoSuchProcess:
                        pass
                previous = current
                process_samples.append((cpu, rss))
                stop.wait(0.1)

        watcher = threading.Thread(target=monitor, daemon=True)
        watcher.start()

    def database_state():
        if not args.verify_db:
            return None
        with closing(sqlite3.connect(args.verify_db.resolve().as_uri() + '?mode=ro', uri=True)) as db:
            total, unique = db.execute('SELECT COUNT(*), COUNT(DISTINCT submission_id) FROM snowflakes').fetchone()
            return {'total': total, 'unique_submission_ids': unique, 'visible': count_visible(db)}

    try:
        before = database_state()
        started = perf_counter()
        with ThreadPoolExecutor(max_workers=args.concurrency) as executor:
            results = list(executor.map(send, range(args.requests)))
        elapsed = perf_counter() - started
        after = database_state()
    finally:
        stop.set()
        if watcher:
            watcher.join()
    times = sorted(result[0] for result in results)
    statuses = Counter(result[1] for result in results)
    writes = sum(result[1] == '201' and result[2] for result in results)
    lock_times = sorted(result[3] for result in results if result[3] is not None)
    report = {
        'mode': args.mode, 'concurrency': args.concurrency, 'requests': args.requests,
        'mean_ms': round(statistics.mean(times), 2),
        'p95_ms': round(times[math.ceil(len(times) * 0.95) - 1], 2),
        'success_pct': round(100 * (statuses['200'] + statuses['201']) / len(times), 2),
        'requests_per_second': round(len(times) / elapsed, 2),
        'status_counts': dict(statuses), 'successful_writes': writes,
        'sqlite_busy_responses': statuses['503/DATABASE_BUSY'],
        'sqlite_write_lock_p95_ms': lock_times[math.ceil(len(lock_times) * 0.95) - 1] if lock_times else None,
        'peak_cpu_pct_one_core_is_100': round(max(sample[0] for sample in process_samples), 1) if process_samples else None,
        'peak_sum_rss_mb': round(max(sample[1] for sample in process_samples) / 1048576, 1) if process_samples else None,
    }
    if before is not None:
        report['db_before'] = before
        report['db_after'] = after
        report['db_matches_responses'] = (
            after['total'] - before['total'] == writes and after['unique_submission_ids'] == after['total']
        )
    print(json.dumps(report, indent=2))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest='command', required=True)
    seed = commands.add_parser('seed')
    seed.add_argument('--db', required=True, type=Path)
    seed.add_argument('--count', default=3000, type=int)
    run = commands.add_parser('run')
    run.add_argument('--url', default='http://127.0.0.1:8000')
    run.add_argument('--mode', choices=['read', 'write', 'mixed'], default='read')
    run.add_argument('--concurrency', default=50, type=int)
    run.add_argument('--requests', default=1000, type=int)
    run.add_argument('--timeout', default=10.0, type=float)
    run.add_argument('--server-pid', type=int)
    run.add_argument('--verify-db', type=Path)
    run.add_argument('--authorized-target', action='store_true')
    args = parser.parse_args()
    try:
        if args.command == 'seed':
            path = args.db.resolve()
            if not 1 <= args.count <= 100000 or path == database_path():
                raise ValueError('supply a separate database and 1 to 100000 test works')
            from backend.config import FRONTEND
            if path.is_relative_to(FRONTEND.resolve()):
                raise ValueError('keep the test database outside frontend')
            seed_database(path, args.count)
            print(f'{args.count} test works seeded in {path}')
        else:
            if min(args.concurrency, args.requests, args.timeout) <= 0:
                raise ValueError('concurrency, requests and timeout must be positive')
            benchmark(args)
    except (ValueError, OSError, sqlite3.Error) as error:
        parser.error(str(error))


if __name__ == '__main__':
    main()

