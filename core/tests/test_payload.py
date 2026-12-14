import pytest

from site_check_core.payload import (
    INVALID_REQUEST,
    REQUEST_TOO_LARGE,
    PayloadError,
    check_body_size,
    load_json_object,
)
from site_check_core.settings import MAX_BODY_BYTES


def test_body_at_the_limit_is_accepted() -> None:
    check_body_size(MAX_BODY_BYTES)


def test_body_over_the_limit_is_too_large() -> None:
    with pytest.raises(PayloadError) as caught:
        check_body_size(MAX_BODY_BYTES + 1)

    assert caught.value.code == REQUEST_TOO_LARGE
    assert str(caught.value) == f"The request body is larger than {MAX_BODY_BYTES} bytes."


def test_json_object_is_returned() -> None:
    assert load_json_object(b'{"type": "Polygon"}') == {"type": "Polygon"}


@pytest.mark.parametrize(
    ("body", "message"),
    [
        (b"not json", "The body is not valid JSON"),
        (b"\xff\xfe", "The body is not valid JSON"),
        (b"[1, 2]", "The body must be a GeoJSON object."),
    ],
)
def test_body_that_is_not_a_json_object_is_invalid(body: bytes, message: str) -> None:
    with pytest.raises(PayloadError, match=message) as caught:
        load_json_object(body)

    assert caught.value.code == INVALID_REQUEST
