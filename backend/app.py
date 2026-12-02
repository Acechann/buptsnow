import os
import re
import sqlite3

from flask import Flask, g, request, send_from_directory
from werkzeug.exceptions import HTTPException, RequestEntityTooLarge

from .config import FRONTEND, database_path, log_level
from .routes import api, fail

def create_app(config=None):
    app = Flask(__name__, static_folder=None)
    app.config.update(
        MAX_CONTENT_LENGTH=int(os.getenv('MAX_CONTENT_LENGTH', '4096')),
        DATABASE_PATH=database_path(),
        APP_ENV=os.getenv('APP_ENV', 'development'),
        SQLITE_LOCK_TIMING=os.getenv('SQLITE_LOCK_TIMING') == '1',
    )
    app.config.update(config or {})

    app.logger.setLevel(log_level())
    app.register_blueprint(api)

    @app.teardown_appcontext
    def close_db(_error):
        connection = g.pop('db', None)
        if connection is not None:
            connection.close()

    @app.after_request
    def headers(response):
        if request.path.startswith('/api/'):
            response.headers.setdefault('Cache-Control', 'no-store')
        if request.path in ('/', '/index.html'):
            response.headers['Cache-Control'] = 'no-cache'
        response.headers['X-Content-Type-Options'] = 'nosniff'
        return response

    @app.before_request
    def limit_submission():
        if request.endpoint == 'snowflakes.submit' and request.content_length is not None:
            if request.content_length > app.config['MAX_CONTENT_LENGTH']:
                raise RequestEntityTooLarge

    @app.errorhandler(HTTPException)
    def http_error(error):
        errors = {
            400: ('INVALID_REQUEST', '请求格式不正确'),
            404: ('NOT_FOUND', '没有找到对应的资源'),
            405: ('METHOD_NOT_ALLOWED', '请求方法不受支持'),
            413: ('PAYLOAD_TOO_LARGE', '提交数据过大'),
        }
        code, message = errors.get(error.code, ('HTTP_ERROR', '请求未能完成'))
        return fail(code, message, error.code)

    @app.errorhandler(sqlite3.Error)
    def database_error(error):
        error_code = getattr(error, 'sqlite_errorcode', 0) & 255
        if error_code in (5, 6) or 'locked' in str(error).lower():
            response, status = fail('DATABASE_BUSY', '雪花正在排队，请稍后重试', 503)
            response.headers['Retry-After'] = '2'
            return response, status
        app.logger.error('SQLite operation failed (%s)', getattr(error, 'sqlite_errorname', 'SQLite error'))
        return fail('INTERNAL_ERROR', '服务暂时出现问题，请稍后重试', 500)

    @app.errorhandler(500)
    def internal_error(_error):
        return fail('INTERNAL_ERROR', '服务暂时出现问题，请稍后重试', 500)

    @app.get('/')
    @app.get('/<path:asset>')
    def frontend(asset='index.html'):
        if app.config['APP_ENV'] == 'production' or not (
            asset == 'index.html' or re.match(r'^(css|js|assets)/', asset)
        ):
            return fail('NOT_FOUND', '没有找到对应的资源', 404)
        return send_from_directory(FRONTEND, asset)

    return app


app = create_app()
