"""Small pure helpers that turn numbers and dates into display text.
No Streamlit in here, so they are easy to test."""
import datetime

from app import config


def money(value) -> str:
    """1234.5 -> '$1,234.50'. Negative: '-$12.00'. None counts as zero."""
    value = float(value or 0)
    sign = "-" if value < -0.005 else ""
    return f"{sign}{config.CURRENCY_SYMBOL}{abs(value):,.2f}"


def qty(value) -> str:
    """12.0 -> '12', 12.5 -> '12.5' (no useless '.0')."""
    value = float(value or 0)
    return f"{value:,.3f}".rstrip("0").rstrip(".")


def days_text(days: int) -> str:
    """Arabic wording for a number of days, with the right plural form."""
    days = int(days)
    if days == 0:
        return "اليوم"
    if days == 1:
        return "يوم واحد"
    if days == 2:
        return "يومان"
    if 3 <= days <= 10:
        return f"{days} أيام"
    return f"{days} يومًا"


def change_text(now, before):
    """Percent change as text, or None when there is nothing to compare with."""
    before = float(before or 0)
    if abs(before) < 0.005:
        return None
    pct = (float(now or 0) - before) / abs(before) * 100
    return f"{pct:+.0f}%"


def parse_date(text: str) -> datetime.date:
    return datetime.date.fromisoformat(text)


def line_total(quantity, unit_price) -> float:
    """Quantity times price, rounded to cents (what the sale will be worth)."""
    return round(float(quantity or 0) * float(unit_price or 0), 2)


def age_level(days) -> str:
    """How worried to be about a debt of this age: 'ok' (<=30 days), 'warn' (<=60), 'late'."""
    days = int(days or 0)
    if days <= 30:
        return "ok"
    if days <= 60:
        return "warn"
    return "late"


def money_ltr(value) -> str:
    """money() wrapped so it keeps its '$' on the left inside Arabic (right-to-left) text."""
    return "⁦" + money(value) + "⁩"


def pct_change(now, before):
    """Percent change from `before` to `now`, or None when there is nothing to compare with."""
    before = float(before or 0)
    if abs(before) < 0.005:
        return None
    return (float(now or 0) - before) / abs(before) * 100


def change_badge(pct, good_up=True):
    """(text, style) for a change: style is 'good', 'bad' or 'flat'.
    good_up=False for things where going up is bad (costs); None for neutral figures."""
    if pct is None:
        return "", "flat"
    text = f"{pct:+.1f}%"
    if good_up is None or abs(pct) < 0.05:
        return text, "flat"
    return text, "good" if (pct > 0) == good_up else "bad"
