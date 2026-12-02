import sqlite3
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from uuid import uuid4

import pytest

from backend.app import create_app
from backend.database import connect, initialize


@pytest.fixture
def app(tmp_path):
    path = tmp_path / 'test.db'
    initialize(path)
    return create_app({'TESTING': True, 'DATABASE_PATH': path, 'APP_ENV': 'development'})


def params(**updates):
    return dict(submission_id=str(uuid4()), shape=2, color=1, decoration=3, rotation=30,
                seed=4294967295, renderer_version=1) | updates


def data(response):
    assert response.json['success'] is True
    return response.json['data']


def test_create_retry_conflict(app):
    payload = params()
    with app.test_client() as client:
        created = client.post('/api/snowflakes', json=payload)
        assert created.status_code == 201
        item = data(created)
        assert item['seed'] == payload['seed']
        assert item['created_at'].endswith('Z')
        assert 'submission_id' not in item
        assert client.post('/api/snowflakes', json=payload).status_code == 200
        assert data(client.post('/api/snowflakes', json=payload)) == item
        assert client.post('/api/snowflakes', json=payload | {'shape': 1}).status_code == 409
        assert data(client.get('/api/stats')) == {'total_snowflakes': 1}
        assert data(client.get(f"/api/snowflakes/{item['id']}")) == item
        assert created.headers['Cache-Control'] == 'no-store'


def test_custom_color_round_trip_and_idempotency(app):
    client = app.test_client()
    payload = params(shape=9, color=0, custom_rgb=0xC75BDA)
    response = client.post('/api/snowflakes', json=payload)
    assert response.status_code == 201
    item = data(response)
    assert item['shape'] == 9
    assert item['custom_rgb'] == 0xC75BDA
    assert data(client.get(f"/api/snowflakes/{item['id']}")) == item
    assert data(client.get('/api/snowflakes?mode=random'))['items'] == [item]
    assert client.post('/api/snowflakes', json=payload).status_code == 200
    assert client.post('/api/snowflakes', json=payload | {'custom_rgb': 0}).status_code == 409


@pytest.mark.parametrize('update', [
    {'shape': True}, {'shape': 10}, {'color': -1}, {'color': '#F5F9FF'}, {'seed': 4294967296},
    {'rotation': 360}, {'decoration': 9}, {'renderer_version': 2}, {'shape': 2.0},
    {'id': 10}, {'created_at': 'tomorrow'}, {'submission_id': "' OR 1=1 --"},
    {'submission_id': 42}, {'color': 0, 'custom_rgb': '#AB1234'},
    {'color': 0, 'custom_rgb': True}, {'color': 0, 'custom_rgb': 0x1000000},
    {'custom_rgb': 0xAB1234},
])
def test_invalid_params(app, update):
    response = app.test_client().post('/api/snowflakes', json=params(**update))
    assert response.status_code == 400
    assert response.json['error']['code'] == 'INVALID_PARAMETERS'


def test_malformed_missing_and_too_large(app):
    client = app.test_client()
    missing = params()
    del missing['seed']
    assert client.post('/api/snowflakes', json=missing).status_code == 400
    assert client.post('/api/snowflakes', data='plain').status_code == 400
    assert client.post('/api/snowflakes', data='{', content_type='application/json').status_code == 400
    response = client.post('/api/snowflakes', data=' ' * 4097, content_type='application/json')
    assert response.status_code == 413
    assert response.json['error']['code'] == 'PAYLOAD_TOO_LARGE'


def test_parallel_retry(app):
    payload = params()

    def send(_):
        return app.test_client().post('/api/snowflakes', json=payload)

    with ThreadPoolExecutor(max_workers=12) as pool:
        results = list(pool.map(send, range(24)))
    assert sorted(r.status_code for r in results) == [200] * 23 + [201]
    assert len({data(r)['id'] for r in results}) == 1


def test_pagination_random_and_hidden(app):
    client = app.test_client()
    assert data(client.get('/api/snowflakes')) == {'items': [], 'next_cursor': None, 'has_more': False}
    ids = [data(client.post('/api/snowflakes', json=params()))['id'] for _ in range(6)]
    first = data(client.get('/api/snowflakes?limit=2'))
    assert [row['id'] for row in first['items']] == ids[-1:-3:-1]
    assert first['has_more']
    latest = data(client.post('/api/snowflakes', json=params()))['id']
    with closing(connect(app.config['DATABASE_PATH'])) as db:
        db.execute('UPDATE snowflakes SET is_visible = 0 WHERE id = ?', (ids[2],))
    second = data(client.get(f"/api/snowflakes?limit=2&cursor={first['next_cursor']}"))
    assert [row['id'] for row in second['items']] == [ids[3], ids[1]]
    random = data(client.get('/api/snowflakes?mode=random&limit=60'))
    assert {row['id'] for row in random['items']} == (set(ids) | {latest}) - {ids[2]}
    assert random['next_cursor'] is None and not random['has_more']
    assert client.get(f'/api/snowflakes/{ids[2]}').status_code == 404
    assert data(client.get('/api/stats')) == {'total_snowflakes': 6}


@pytest.mark.parametrize('query', [
    'limit=0', 'limit=61', 'limit=2&limit=3', 'mode=unexpected', 'mode=random&cursor=2',
    'cursor=9223372036854775808', 'cursor=1%20OR%201=1',
])
def test_query_validation(app, query):
    assert app.test_client().get(f'/api/snowflakes?{query}').status_code == 400


def test_initialization_reopen_health_and_static(app):
    client = app.test_client()
    data(client.post('/api/snowflakes', json=params()))
    path = app.config['DATABASE_PATH']
    initialize(path)
    with closing(connect(path)) as db:
        assert db.execute('PRAGMA journal_mode').fetchone()[0] == 'wal'
        with pytest.raises(sqlite3.IntegrityError):
            db.execute('UPDATE snowflakes SET shape = 10')
    reopened = create_app({'DATABASE_PATH': path}).test_client()
    assert data(reopened.get('/api/stats'))['total_snowflakes'] == 1
    assert data(reopened.get('/api/health'))['status'] == 'ok'
    assert client.get('/').status_code == 200
    assert client.get('/assets/campus.svg').status_code == 200
    assert client.get('/data/test.db').status_code == 404


def test_database_busy_and_uninitialized(app, tmp_path, monkeypatch):
    monkeypatch.setenv('SQLITE_BUSY_TIMEOUT', '30')
    path = app.config['DATABASE_PATH']
    with closing(connect(path)) as db:
        db.execute('BEGIN IMMEDIATE')
        response = app.test_client().post('/api/snowflakes', json=params())
    assert response.status_code == 503
    assert response.headers['Retry-After'] == '2'
    assert response.json['error']['code'] == 'DATABASE_BUSY'
    missing = create_app({'DATABASE_PATH': tmp_path / 'missing.db'}).test_client()
    assert missing.get('/api/health').status_code == 503

