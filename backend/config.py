import os
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
FRONTEND = ROOT / 'frontend'
RANGES = {
    'shape': (0, 9), 'color': (0, 6), 'decoration': (0, 8),
    'rotation': (0, 359), 'seed': (0, 4294967295), 'renderer_version': (1, 1),
}


def database_path():
    path = Path(os.getenv('DATABASE_PATH', ROOT / 'data' / 'snowflakes.db')).resolve()
    if path.is_relative_to(FRONTEND.resolve()):
        raise ValueError('DATABASE_PATH must be outside frontend')
    return path



def log_level():
    return os.getenv('LOG_LEVEL', 'INFO').upper()
