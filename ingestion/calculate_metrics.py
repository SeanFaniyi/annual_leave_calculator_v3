"""Annual leave calculation for the Calculate YTD page.

HOW IT WORKS
1. Load employee details, payroll records and special-case periods.
2. Give each payroll to the financial year (1 April to 31 March) of its cutoff.
3. Exclude employees with a special case in the selected financial year.
4. ACTUAL: leave accrues at 12.07% of the hours worked this year. This is the
   real figure, and leave is allocated from it.
5. ESTIMATE: the same sum on a past full year of hours. This is for planning
   only, and is only given to employees with at least 1 year of service.
6. CONTRACTED MINIMUM: contracted weekly hours x 5.6, for fixed-hours staff.

The page supplies the financial year and the date to calculate to.
config.settings.DEBUG_MODE selects test or live employee and payroll data.
"""

import math
import sqlite3
from contextlib import closing
from datetime import date, datetime, timedelta
from pathlib import Path

from openpyxl import load_workbook
from ingestion.staff_info_loader import load_employee_data
from config import settings


PROJECT_ROOT = Path(__file__).resolve().parent.parent
TEST_DATABASE_PATH = PROJECT_ROOT / "tests" / "test.db"
REAL_DATABASE_PATH = PROJECT_ROOT / "database" / "payroll.db"
SPECIAL_CASES_FILE = PROJECT_ROOT / "config" / "special_cases.xlsx"

HOLIDAY_ACCRUAL_RATE = 0.1207
ANNUAL_HOLIDAY_WEEKS = 5.6
BOOK_AHEAD_SHARE = 0.8  # Company guide: usually up to 80% of the estimate.

BASIS_FULL_YEAR = "Full fin year"
BASIS_PAST_12_MONTHS = "Past 12 months"


def get_financial_year_dates(start_year):
    """Return the financial year start and end dates (1 April to 31 March)."""
    return date(start_year, 4, 1), date(start_year + 1, 3, 31)


def parse_date(value):
    """Convert an Excel date or supported date string to a date."""
    if isinstance(value, datetime):
        return value.date()
    if isinstance(value, date):
        return value
    value = str(value).strip()
    for fmt in ("%Y-%m-%d", "%d-%m-%Y", "%d/%m/%Y"):
        try:
            return datetime.strptime(value, fmt).date()
        except ValueError:
            pass
    raise ValueError(f"Unrecognised date in special_cases.xlsx: {value!r}")


def overlap_days(start_a, end_a, start_b, end_b):
    """Count inclusive days shared by two date ranges; return zero if none overlap."""
    start = max(start_a, start_b)
    end = min(end_a, end_b)
    if start > end:
        return 0
    return (end - start).days + 1


def load_special_case_periods():
    """Read special-case periods from the first sheet of special_cases.xlsx.

    Required headers: Employee, Date Start, Date End, Reason.
    The worksheet name does not matter.
    """
    if not SPECIAL_CASES_FILE.exists():
        raise FileNotFoundError(
            f"Special-cases workbook not found: {SPECIAL_CASES_FILE}"
        )

    workbook = load_workbook(
        SPECIAL_CASES_FILE,
        data_only=True,
        read_only=True
    )

    try:
        sheet = workbook.worksheets[0]
        rows = sheet.iter_rows(values_only=True)
        headers = next(rows, None)

        if not headers:
            return []

        columns = {
            str(value).strip(): index
            for index, value in enumerate(headers)
            if value is not None and str(value).strip()
        }

        required = {"Employee", "Date Start", "Date End", "Reason"}
        missing = required - columns.keys()

        if missing:
            raise ValueError(
                "special_cases.xlsx is missing required columns: "
                + ", ".join(sorted(missing))
            )

        special_case_periods = []

        for row in rows:
            employee_name = row[columns["Employee"]]
            start_value = row[columns["Date Start"]]

            if not employee_name or not start_value:
                continue

            end_value = row[columns["Date End"]]

            special_case_periods.append({
                "name": str(employee_name).strip(),
                "start_date": parse_date(start_value),
                "end_date": parse_date(end_value) if end_value else date.max,
                "reason": str(
                    row[columns["Reason"]] or "Special case"
                ).strip(),
            })

        return special_case_periods

    finally:
        workbook.close()


def load_payroll_records(use_test_data, payroll_cutoff_date):
    """Read payroll rows up to the selected cutoff date."""

    database_path = (
        TEST_DATABASE_PATH
        if use_test_data
        else REAL_DATABASE_PATH
    )

    if not database_path.exists():
        database_type = "test" if use_test_data else "real payroll"

        raise FileNotFoundError(
            f"The {database_type} database was not found: {database_path}"
        )

    # Explicitly close the SQLite connection when the query finishes.
    # The SQLite connection context manager alone does not close it.
    with closing(sqlite3.connect(database_path)) as connection:

        rows = connection.execute("""
            SELECT payroll_months.cutoff_date,
                   payroll_records.employee_name,
                   payroll_records.effective_hours,
                   payroll_records.holiday_pay,
                   payroll_records.expected_rate
            FROM payroll_records
            JOIN payroll_months
              ON payroll_records.payroll_month_id = payroll_months.id
            WHERE payroll_months.cutoff_date <= ?
            ORDER BY payroll_months.cutoff_date
        """, (
            payroll_cutoff_date.isoformat(),
        )).fetchall()

    # Each database record belongs to the payroll month identified by its cutoff date.
    # Do not reconstruct/split coverage dates: the payroll month is the allocation unit.
    records = []

    for (
        cutoff_date_text,
        employee_name,
        normal_effective_hours,
        holiday_pay_amount,
        expected_hourly_rate,
    ) in rows:

        payroll_cutoff_date = date.fromisoformat(cutoff_date_text)

        payroll_fy_start_year = (
            payroll_cutoff_date.year
            if payroll_cutoff_date.month >= 4
            else payroll_cutoff_date.year - 1
        )

        records.append({
            "cutoff_date": payroll_cutoff_date,
            "financial_year_start_year": payroll_fy_start_year,
            "name": employee_name,
            "normal_effective_hours": normal_effective_hours or 0,
            "estimated_holiday_hours": (
                (holiday_pay_amount or 0) / expected_hourly_rate
                if expected_hourly_rate
                else 0
            ),
        })

    return records


def add_one_year(value):
    """Return the one-year anniversary (29 February becomes 1 March)."""
    try:
        return value.replace(year=value.year + 1)
    except ValueError:
        return date(value.year + 1, 3, 1)


def find_current_special_case(
    employee_name,
    special_case_periods,
    current_fy_start,
    current_fy_end,
):
    """Return the special case that falls in the selected financial year."""
    for case in special_case_periods:
        if case["name"] == employee_name and overlap_days(
            case["start_date"],
            case["end_date"],
            current_fy_start,
            current_fy_end,
        ):
            return case

    return None


def calculate_accrued_leave(monthly_hours):
    """Return leave accrued at 12.07% of the hours worked in each payroll.

    settings.ROUND_LEAVE_EACH_PAYROLL:
    True rounds each payroll to the nearest hour (30 minutes rounds up).
    False adds up the exact figures, then rounds up once at the end.
    """
    exact = [
        round(hours * HOLIDAY_ACCRUAL_RATE, 8)
        for hours in monthly_hours
    ]

    if settings.ROUND_LEAVE_EACH_PAYROLL:
        return float(sum(math.floor(leave + 0.5) for leave in exact))

    return float(math.ceil(round(sum(exact), 6)))


def calculate_average_weekly_hours(records, cutoffs, all_cutoffs, start, end):
    """Average paid hours per week over the payrolls in cutoffs.

    Paid holiday is included, so taking leave does not lower the average.
    Only the days the employee was employed for are counted.
    """
    if not cutoffs:
        return 0.0

    earlier = [cutoff for cutoff in all_cutoffs if cutoff < cutoffs[0]]

    # Each payroll starts the day after the previous one. The first payroll
    # ever loaded has nothing before it, so treat it as one calendar month.
    if earlier:
        period_start = earlier[-1] + timedelta(days=1)
    else:
        first = cutoffs[0]
        previous_month_end = first.replace(day=1) - timedelta(days=1)
        period_start = (
            first.replace(day=1)
            if (first + timedelta(days=1)).day == 1
            else previous_month_end.replace(
                day=min(first.day, previous_month_end.day)
            ) + timedelta(days=1)
        )

    days = overlap_days(start, end, period_start, cutoffs[-1])

    if not days:
        return 0.0

    paid_hours = sum(
        record["normal_effective_hours"] + record["estimated_holiday_hours"]
        for record in records
        if record["cutoff_date"] in cutoffs
    )

    return paid_hours / (days / 7)


def calculate_estimate(
    records,
    all_cutoffs,
    start_date,
    end_date,
    calculation_date,
    reference_fy_start,
    reference_fy_end,
):
    """Estimate a full year of leave from past hours. Planning only.

    Employed for all of the last financial year: use that year.
    Employed for 1+ year, but not all of it: use the last 12 payrolls.
    Under 1 year, or fewer than 12 payrolls loaded: no estimate.
    """
    if add_one_year(start_date) > calculation_date:
        return None

    last_year = [
        cutoff for cutoff in all_cutoffs
        if reference_fy_start <= cutoff <= reference_fy_end
    ]

    if start_date <= reference_fy_start and len(last_year) >= 12:
        basis, cutoffs = BASIS_FULL_YEAR, last_year
    else:
        basis = BASIS_PAST_12_MONTHS
        cutoffs = [
            cutoff for cutoff in all_cutoffs if cutoff <= end_date
        ][-12:]

    if len(cutoffs) < 12:
        return None

    used = [record for record in records if record["cutoff_date"] in cutoffs]

    estimated_leave = calculate_accrued_leave(
        record["normal_effective_hours"] for record in used
    )

    return {
        "basis": basis,
        "hours_worked": sum(
            record["normal_effective_hours"] for record in used
        ),
        "holiday_taken_hours": sum(
            record["estimated_holiday_hours"] for record in used
        ),
        "average_weekly_hours": calculate_average_weekly_hours(
            used, cutoffs, all_cutoffs, start_date, end_date
        ),
        "leave_hours": estimated_leave,
        "book_ahead_hours": estimated_leave * BOOK_AHEAD_SHARE,
    }


def calculate_employee_ytd_results(
    financial_year_start_year,
    payroll_cutoff_date,
):
    """Calculate leave for the selected financial year and date.

    The data source is controlled centrally by config.settings.DEBUG_MODE:
    True uses tests/test.db and test staff details; False uses the live data.
    """

    if not isinstance(financial_year_start_year, int):
        raise TypeError(
            "financial_year_start_year must be an integer, e.g. 2026"
        )

    if isinstance(payroll_cutoff_date, datetime):
        payroll_cutoff_date = payroll_cutoff_date.date()

    if not isinstance(payroll_cutoff_date, date):
        raise TypeError(
            "payroll_cutoff_date must be a datetime.date value"
        )

    current_fy_start, current_fy_end = get_financial_year_dates(
        financial_year_start_year
    )

    if not current_fy_start <= payroll_cutoff_date <= current_fy_end:
        raise ValueError(
            f"The cutoff date must fall within the selected financial year "
            f"({current_fy_start.isoformat()} to {current_fy_end.isoformat()})."
        )

    reference_fy_start, reference_fy_end = get_financial_year_dates(
        financial_year_start_year - 1
    )

    use_test_data = settings.DEBUG_MODE

    employee_details_list = load_employee_data(test_data=use_test_data)
    records = load_payroll_records(use_test_data, payroll_cutoff_date)
    special_case_periods = load_special_case_periods()

    # Every payroll loaded so far, including ones an employee is not on.
    all_cutoffs = sorted({record["cutoff_date"] for record in records})

    current_cutoffs = [
        cutoff for cutoff in all_cutoffs if cutoff >= current_fy_start
    ]

    employee_results = []
    excluded_employee_log = []

    for employee in employee_details_list:

        employee_name = employee["name"]
        start_date = date.fromisoformat(employee["start_date"])

        leaving_date_value = (
            employee.get("date_left")
            or employee.get("end_date")
        )

        leaving_date = (
            date.fromisoformat(leaving_date_value)
            if leaving_date_value
            else date.max
        )

        # A future leaving date does not count until that date is reached.
        has_left = leaving_date <= payroll_cutoff_date
        end_date = min(leaving_date, payroll_cutoff_date)

        employee_records = [
            record for record in records if record["name"] == employee_name
        ]

        current_records = [
            record for record in employee_records
            if record["cutoff_date"] in current_cutoffs
        ]

        days_employed_this_year = overlap_days(
            start_date, end_date, current_fy_start, current_fy_end
        )

        # Skip people who left before this financial year, or who have not
        # started yet, unless they were still paid something in it.
        if not days_employed_this_year and not any(
            record["normal_effective_hours"]
            or record["estimated_holiday_hours"]
            for record in current_records
        ):
            continue

        case = find_current_special_case(
            employee_name,
            special_case_periods,
            current_fy_start,
            current_fy_end,
        )

        if case:
            excluded_employee_log.append({
                "name": employee_name,
                "reason": case["reason"],
                "start_date": case["start_date"].isoformat(),
                "end_date": (
                    None
                    if case["end_date"] == date.max
                    else case["end_date"].isoformat()
                ),
            })
            continue

        # ACTUAL: leave is earned on this year's hours only.
        leave_accrued = calculate_accrued_leave(
            record["normal_effective_hours"] for record in current_records
        )

        leave_taken = sum(
            record["estimated_holiday_hours"] for record in current_records
        )

        # CONTRACTED MINIMUM: a full year is contracted hours x 5.6.
        # Reduce it for anyone who joined or left during the year.
        contracted_weekly_hours = (
            employee.get("contracted_weekly_hours") or None
        )

        contracted_minimum = None

        if contracted_weekly_hours:
            days_in_year = (current_fy_end - current_fy_start).days + 1
            days_covered = overlap_days(
                start_date,
                leaving_date if has_left else current_fy_end,
                current_fy_start,
                current_fy_end,
            )
            contracted_minimum = (
                contracted_weekly_hours
                * ANNUAL_HOLIDAY_WEEKS
                * days_covered
                / days_in_year
            )

        # Keep values unrounded here, apart from the leave rounding above.
        employee_results.append({
            "name": employee_name,
            "start_date": start_date.isoformat(),
            "has_left": has_left,
            "date_left": leaving_date.isoformat() if has_left else None,
            "contracted_weekly_hours": contracted_weekly_hours,
            "contracted_minimum_leave_hours": contracted_minimum,
            "estimate": calculate_estimate(
                employee_records,
                all_cutoffs,
                start_date,
                end_date,
                payroll_cutoff_date,
                reference_fy_start,
                reference_fy_end,
            ),
            "hours_worked": sum(
                record["normal_effective_hours"]
                for record in current_records
            ),
            "average_weekly_hours": calculate_average_weekly_hours(
                current_records,
                current_cutoffs,
                all_cutoffs,
                start_date,
                end_date,
            ),
            "leave_accrued_hours": leave_accrued,
            "leave_taken_hours": leave_taken,
            "accrued_remaining_hours": leave_accrued - leave_taken,
            "carry_over_hours": float(employee.get("carry_over_hours") or 0),
            "last_payroll_date": (
                current_cutoffs[-1].isoformat() if current_cutoffs else None
            ),
        })

    return employee_results, excluded_employee_log


def main():
    """Allow the engine to be run directly using today's date."""

    today = date.today()
    start_year = today.year if today.month >= 4 else today.year - 1

    employee_results, excluded_employee_log = (
        calculate_employee_ytd_results(start_year, today)
    )

    print(f"Data source: {'TEST' if settings.DEBUG_MODE else 'REAL PAYROLL'}")
    print(f"Financial year: {start_year}/{start_year + 1}, up to {today}\n")

    for employee in employee_results:
        estimate = employee["estimate"]
        print(
            f"{employee['name']}: "
            f"estimate {estimate['leave_hours']:.1f}h "
            f"({estimate['basis']}), "
            if estimate
            else f"{employee['name']}: no estimate, ",
            end="",
        )
        print(
            f"accrued {employee['leave_accrued_hours']:.1f}h, "
            f"taken {employee['leave_taken_hours']:.1f}h, "
            f"remaining {employee['accrued_remaining_hours']:.1f}h"
        )

    for item in excluded_employee_log:
        print(
            f"Excluded: {item['name']}: {item['reason']} "
            f"({item['start_date']} to {item['end_date'] or 'ongoing'})"
        )


if __name__ == "__main__":
    main()
