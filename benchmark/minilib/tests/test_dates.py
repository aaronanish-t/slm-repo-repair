import pytest

from minilib.dates import add_days, day_of_year, days_in_month, is_leap_year


@pytest.mark.parametrize("year, leap", [(2024, True), (2023, False), (1900, False), (2000, True), (2100, False)])
def test_is_leap_year(year, leap):
    assert is_leap_year(year) is leap


def test_days_in_month_regular():
    assert [days_in_month(2023, m) for m in range(1, 13)] == [31, 28, 31, 30, 31, 30, 31, 31, 30, 31, 30, 31]


def test_days_in_month_february_leap():
    assert days_in_month(2024, 2) == 29
    assert days_in_month(1900, 2) == 28


@pytest.mark.parametrize("month", [0, 13])
def test_days_in_month_rejects_bad_month(month):
    with pytest.raises(ValueError):
        days_in_month(2024, month)


def test_day_of_year():
    assert day_of_year(2023, 1, 1) == 1
    assert day_of_year(2023, 3, 1) == 60
    assert day_of_year(2024, 3, 1) == 61
    assert day_of_year(2023, 12, 31) == 365
    assert day_of_year(2024, 12, 31) == 366


def test_day_of_year_rejects_bad_day():
    with pytest.raises(ValueError):
        day_of_year(2023, 2, 29)
    with pytest.raises(ValueError):
        day_of_year(2023, 1, 0)


def test_add_days_forward():
    assert add_days(2023, 1, 30, 1) == (2023, 1, 31)
    assert add_days(2023, 1, 31, 1) == (2023, 2, 1)
    assert add_days(2024, 2, 28, 1) == (2024, 2, 29)
    assert add_days(2023, 12, 31, 1) == (2024, 1, 1)
    assert add_days(2023, 1, 1, 365) == (2024, 1, 1)


def test_add_days_backward():
    assert add_days(2024, 3, 1, -1) == (2024, 2, 29)
    assert add_days(2024, 1, 1, -1) == (2023, 12, 31)
    assert add_days(2024, 1, 10, -10) == (2023, 12, 31)


def test_add_days_zero():
    assert add_days(2024, 5, 17, 0) == (2024, 5, 17)
