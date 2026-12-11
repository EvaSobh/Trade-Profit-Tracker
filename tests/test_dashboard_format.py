from dashboard.format import change_text, days_text, money, qty


def test_money():
    assert money(1234.5) == "$1,234.50"
    assert money(-12) == "-$12.00"
    assert money(None) == "$0.00"


def test_qty():
    assert qty(12.0) == "12"
    assert qty(12.5) == "12.5"
    assert qty(1000) == "1,000"


def test_days_text():
    assert days_text(0) == "اليوم"
    assert days_text(2) == "يومان"
    assert days_text(5) == "5 أيام"
    assert days_text(88) == "88 يومًا"


def test_change_text():
    assert change_text(110, 100) == "+10%"
    assert change_text(50, 100) == "-50%"
    assert change_text(5, 0) is None


def test_line_total():
    from dashboard.format import line_total
    assert line_total(3, 2.5) == 7.5
    assert line_total(0.1, 3) == 0.3
    assert line_total(None, 5) == 0


def test_age_level():
    from dashboard.format import age_level
    assert age_level(0) == "ok"
    assert age_level(30) == "ok"
    assert age_level(31) == "warn"
    assert age_level(60) == "warn"
    assert age_level(61) == "late"


def test_money_ltr_keeps_the_amount_readable_inside_arabic():
    from dashboard.format import money_ltr
    assert money_ltr(5) == "⁦$5.00⁩"
