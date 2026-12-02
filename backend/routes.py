import sqlite3

from flask import Blueprint, current_app, g, jsonify, request

from .database import COLUMNS, VISIBLE, connect, count_visible, create
from .validators import MAX_ID, integer, parse_submission

api = Blueprint('snowflakes', __name__)
READ_CACHE = 'public, max-age=5'


def db():
    if 'db' not in g:
        g.db = connect(current_app.config['DATABASE_PATH'])
    return g.db


def fail(code, message, status):
    return jsonify(success=False, error=dict(code=code, message=message)), status


def ok(data, status=200, cache='no-store'):
    response = jsonify(success=True, data=data)
    response.headers['Cache-Control'] = cache
    return response, status



@api.post('/api/snowflakes')
def submit():
    if not request.is_json:
        return fail('INVALID_REQUEST', '请提交 JSON 格式的雪花参数', 400)
    try:
        if request.mimetype != 'application/json':
            raise ValueError
        token, values, custom_rgb = parse_submission(request.get_json())
    except ValueError:
        return fail('INVALID_PARAMETERS', '雪花参数不合法', 400)

    row, inserted, lock_ms = create(db(), token, values, custom_rgb)
    if row is None:
        return fail('SUBMISSION_CONFLICT', '此提交编号已用于另一片雪花', 409)
    response, status = ok(row, 201 if inserted else 200)
    if current_app.config['SQLITE_LOCK_TIMING']:
        response.headers['Server-Timing'] = f'sqlite-write-lock;dur={lock_ms:.2f}'
    return response, status

@api.get('/api/snowflakes')
def listing():
    args = request.args
    mode = args.get('mode', 'latest')
    try:
        if (args.keys() - {'mode', 'limit', 'cursor'}
                or any(len(args.getlist(key)) != 1 for key in args)
                or mode not in ('latest', 'random')
                or (mode == 'random' and 'cursor' in args)):
            raise ValueError
        limit = integer(args.get('limit', '24'), 1, 60)
        cursor = integer(args['cursor'], 1, MAX_ID) if 'cursor' in args else None
    except ValueError:
        return fail('INVALID_PARAMETERS', '作品列表参数不合法', 400)

    if mode == 'random':
        rows = db().execute(
            f'SELECT {COLUMNS} FROM snowflakes WHERE {VISIBLE} ORDER BY RANDOM() LIMIT ?', (limit,)
        ).fetchall()
        return ok(dict(items=[dict(row) for row in rows], next_cursor=None, has_more=False))

    where, bindings = (' AND id < ?', (cursor,)) if cursor is not None else ('', ())
    rows = db().execute(
        f'SELECT {COLUMNS} FROM snowflakes WHERE {VISIBLE}{where} ORDER BY id DESC LIMIT ?',
        (*bindings, limit + 1),
    ).fetchall()
    items = [dict(row) for row in rows[:limit]]
    more = len(rows) > limit
    return ok(dict(items=items, next_cursor=items[-1]['id'] if more else None, has_more=more),
              cache=READ_CACHE)

@api.get('/api/snowflakes/<snowflake_id>')
def detail(snowflake_id):
    try:
        number = integer(snowflake_id, 1, MAX_ID)
    except ValueError:
        return fail('NOT_FOUND', '没有找到这片雪花', 404)
    row = db().execute(
        f'SELECT {COLUMNS} FROM snowflakes WHERE {VISIBLE} AND id = ?', (number,)
    ).fetchone()
    return (ok(dict(row)) if row else
            fail('NOT_FOUND', '没有找到这片雪花', 404))

@api.get('/api/stats')
def stats():
    return ok(dict(total_snowflakes=count_visible(db())), cache=READ_CACHE)

@api.get('/api/health')
def health():
    try:
        db().execute('SELECT id FROM snowflakes LIMIT 1').fetchone()
    except sqlite3.Error:
        return fail('UNAVAILABLE', '服务暂时不可用', 503)
    return ok(dict(status='ok'))

