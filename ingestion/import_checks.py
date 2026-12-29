"""Checks that the right payroll month is being imported."""

from datetime import date, datetime

from database.month_handler import get_all_months
from ui.signals import log_msg_bus


# "Apr-26" is how Moneysoft CSV files show it. XLSX files hold a full date.
MONTH_FORMATS = (
    "%Y-%m-%d %H:%M:%S",
    "%Y-%m-%d",
    "%d/%m/%Y",
    "%b-%y",
    "%b-%Y",
    "%b %y",
    "%b %Y",
    "%B %Y",
)


def parse_report_month(text):
    """Return (year, month) from a report heading, or None if unreadable."""

    for month_format in MONTH_FORMATS:
        try:
            parsed = datetime.strptime(str(text).strip(), month_format)
        except ValueError:
            continue

        return parsed.year, parsed.month

    return None


def warn_about_wrong_month(hourly_month, main_month, payroll_end_date):
    """Warn when a file is not for the month picked on screen."""

    for file_name, text in (("Hourly", hourly_month), ("Main", main_month)):
        report_month = parse_report_month(text)

        if report_month is None:
            log_msg_bus.critical(
                f"CHECK THE MONTH: could not read the month in the "
                f"{file_name} file (found '{text}')."
            )

        elif report_month != (payroll_end_date.year, payroll_end_date.month):
            log_msg_bus.critical(
                f"WRONG MONTH? The {file_name} file is for "
                f"{date(*report_month, 1):%B %Y}, but you picked "
                f"{payroll_end_date:%d %B %Y}. Do not stage this month "
                "until you have checked."
            )


def warn_about_existing_month(payroll_end_date, db_path=None):
    """Warn when this calendar month is already in the database."""

    for month in get_all_months(db_path):
        saved_date = date.fromisoformat(month["cutoff_date"])

        if (saved_date.year, saved_date.month) == (
            payroll_end_date.year, payroll_end_date.month
        ):
            log_msg_bus.critical(
                f"DUPLICATE MONTH? {payroll_end_date:%B %Y} is already "
                f"saved (cutoff {saved_date:%d %B %Y}). Staging it again "
                "would count everyone's hours twice."
            )
