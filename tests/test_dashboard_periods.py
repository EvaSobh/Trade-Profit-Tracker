import datetime

import pytest

from dashboard.format import change_badge, pct_change
from dashboard.periods import comparison_range, preset_range

D = datetime.date


def test_presets():
    today = D(2026, 12, 12)
    assert preset_range("this_month", today) == (D(2026, 12, 1), D(2026, 12, 12))
    assert preset_range("last_month", today) == (D(2026, 11, 1), D(2026, 11, 30))
    assert preset_range("last_30", today) == (D(2026, 11, 13), D(2026, 12, 12))
    assert preset_range("this_year", today) == (D(2026, 1, 1), D(2026, 12, 12))
    assert preset_range("last_year", today) == (D(2025, 1, 1), D(2025, 12, 31))
    with pytest.raises(ValueError):
        preset_range("custom", today)


def test_january_last_month_goes_back_to_december():
    assert preset_range("last_month", D(2027, 1, 15)) == (D(2026, 12, 1), D(2026, 12, 31))


def test_whole_month_compares_with_the_whole_previous_month():
    assert comparison_range(D(2026, 11, 1), D(2026, 11, 30)) == (D(2026, 10, 1), D(2026, 10, 31))


def test_month_so_far_compares_with_the_same_days_last_month():
    assert comparison_range(D(2026, 12, 1), D(2026, 12, 12)) == (D(2026, 11, 1), D(2026, 11, 12))


def test_month_so_far_is_capped_by_a_shorter_previous_month():
    # 31 March days so far vs a 28-day February
    assert comparison_range(D(2026, 3, 1), D(2026, 3, 30)) == (D(2026, 2, 1), D(2026, 2, 28))


def test_whole_year_and_year_so_far():
    assert comparison_range(D(2026, 1, 1), D(2026, 12, 31)) == (D(2025, 1, 1), D(2025, 12, 31))
    assert comparison_range(D(2026, 1, 1), D(2026, 12, 12)) == (D(2025, 1, 1), D(2025, 12, 12))
    assert comparison_range(D(2028, 1, 1), D(2028, 2, 29)) == (D(2027, 1, 1), D(2027, 2, 28))


def test_any_other_period_uses_the_days_just_before():
    assert comparison_range(D(2026, 11, 13), D(2026, 12, 12)) == (D(2026, 10, 14), D(2026, 11, 12))


def test_pct_change_and_badge():
    assert pct_change(110, 100) == pytest.approx(10.0)
    assert pct_change(-53.51, -27.7) == pytest.approx(-93.18, abs=0.01)  # a bigger loss is worse
    assert pct_change(5, 0) is None
    assert change_badge(10.0, True) == ("+10.0%", "good")
    assert change_badge(10.0, False) == ("+10.0%", "bad")       # costs going up is bad
    assert change_badge(-4.0, False) == ("-4.0%", "good")
    assert change_badge(10.0, None) == ("+10.0%", "flat")
    assert change_badge(None) == ("", "flat")
