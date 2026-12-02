from uuid import uuid4

import pytest

from backend.validators import MAX_ID, integer, parse_submission


def test_submission_accepts_boundary_values_and_canonicalizes_uuid():
    token = str(uuid4())
    payload = dict(submission_id=token.upper(), shape=5, color=6, decoration=4,
                   rotation=359, seed=4294967295, renderer_version=1)
    assert parse_submission(payload) == (token, (5, 6, 4, 359, 4294967295, 1), None)


@pytest.mark.parametrize('text', ['', '١', ' 1', '+1', str(MAX_ID + 1)])
def test_query_integer_rejects_out_of_format_or_out_of_range(text):
    with pytest.raises(ValueError):
        integer(text, 1, MAX_ID)

