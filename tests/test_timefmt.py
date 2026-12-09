from datetime import datetime, timezone

from app.utilities.timefmt import format_local_datetime


def test_formats_utc_datetime_as_trinidad_time() -> None:
    value = datetime(2026, 12, 9, 0, 35, 36, 982561, tzinfo=timezone.utc)

    assert format_local_datetime(value) == "08 Dec 2026, 8:35 PM"


def test_naive_datetime_is_treated_as_utc() -> None:
    naive = datetime.fromisoformat("2026-12-09T00:35:36.982561")
    aware = datetime(2026, 12, 9, 0, 35, 36, 982561, tzinfo=timezone.utc)

    assert format_local_datetime(naive) == format_local_datetime(aware)


def test_none_formats_as_empty_string() -> None:
    assert format_local_datetime(None) == ""


def test_string_is_returned_unchanged() -> None:
    value = "08 Dec 2026, 8:35 PM"

    assert format_local_datetime(value) == value
