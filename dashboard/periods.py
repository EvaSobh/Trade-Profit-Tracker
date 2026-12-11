"""Pure date helpers for the reports page: preset periods and what to compare them with."""
import calendar
import datetime

PRESET_KEYS = ["this_month", "last_month", "last_30", "this_year", "last_year", "custom"]


def _month_end(year: int, month: int) -> datetime.date:
    return datetime.date(year, month, calendar.monthrange(year, month)[1])


def preset_range(key: str, today: datetime.date):
    """(date_from, date_to) for a named period. 'custom' is chosen by the user, not here."""
    if key == "this_month":
        return today.replace(day=1), today
    if key == "last_month":
        end = today.replace(day=1) - datetime.timedelta(days=1)
        return end.replace(day=1), end
    if key == "last_30":
        return today - datetime.timedelta(days=29), today
    if key == "this_year":
        return datetime.date(today.year, 1, 1), today
    if key == "last_year":
        return datetime.date(today.year - 1, 1, 1), datetime.date(today.year - 1, 12, 31)
    raise ValueError(key)


def comparison_range(date_from: datetime.date, date_to: datetime.date):
    """The period to compare with, always like for like:
    a whole month -> the whole previous month; the first days of a month -> the same days of
    the previous month; a whole year or the year so far -> the same dates last year;
    anything else -> the same number of days just before."""
    year, month = date_from.year, date_from.month
    if date_from.day == 1 and date_to.year == year and date_to.month == month:
        prev_end = date_from - datetime.timedelta(days=1)
        prev_first = prev_end.replace(day=1)
        if date_to == _month_end(year, month):
            return prev_first, prev_end                     # whole month
        same_days = prev_first + datetime.timedelta(days=date_to.day - 1)
        return prev_first, min(same_days, prev_end)         # month so far

    if date_from == datetime.date(year, 1, 1) and date_to.year == year:
        last_day = calendar.monthrange(year - 1, date_to.month)[1]
        return datetime.date(year - 1, 1, 1), datetime.date(year - 1, date_to.month,
                                                           min(date_to.day, last_day))

    length = (date_to - date_from).days + 1
    prev_to = date_from - datetime.timedelta(days=1)
    return prev_to - datetime.timedelta(days=length - 1), prev_to
