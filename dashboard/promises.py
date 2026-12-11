"""Wording for a shop's payment promise, shared by the reminders and debts pages."""
from dashboard import texts
from dashboard.format import money_ltr


def progress_text(promise) -> str:
    """'waiting' / 'partly' / 'kept' as a short Arabic phrase."""
    if not promise:
        return ""
    if promise["progress"] == "kept":
        return texts.P_KEPT
    if promise["progress"] == "partly":
        return (f'{texts.P_PARTLY}: {money_ltr(promise["paid_since"])} '
                f'{texts.P_OF} {money_ltr(promise["promised_amount"])}')
    return texts.P_WAITING


def is_broken(promise) -> bool:
    """The promised date has passed and the shop did not keep it."""
    return promise["days_until"] < 0 and promise["progress"] != "kept"
