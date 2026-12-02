from uuid import UUID

from .config import RANGES
from .database import FIELDS

MAX_ID = 9223372036854775807


def integer(value, minimum, maximum):
    if (not value or len(value) > 19 or not value.isascii() or not value.isdigit()
            or not minimum <= int(value) <= maximum):
        raise ValueError
    return int(value)


def parse_submission(payload):
    if not isinstance(payload, dict) or (payload.keys() - {'custom_rgb'}) != {'submission_id', *FIELDS}:
        raise ValueError
    token = payload['submission_id']
    if not isinstance(token, str) or len(token) != 36 or str(UUID(token)) != token.lower():
        raise ValueError
    for key, (low, high) in RANGES.items():
        if type(payload[key]) is not int or not low <= payload[key] <= high:
            raise ValueError
    custom_rgb = payload.get('custom_rgb')
    if custom_rgb is not None and (
        type(custom_rgb) is not int or not 0 <= custom_rgb <= 0xFFFFFF or payload['color'] != 0
    ):
        raise ValueError
    return token.lower(), tuple(payload[key] for key in FIELDS), custom_rgb

