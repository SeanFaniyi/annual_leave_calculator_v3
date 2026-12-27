
"""YTD annual leave calculation with beginner-friendly names.

PIPELINE OVERVIEW
1. Load employee details, payroll records, and special-case periods.
2. Assign each payroll record to the financial year of its cutoff month.
3. Exclude employees whose special case overlaps either relevant financial year.
4. Total each employee's payroll hours in the reference and calculation financial years.
5. Calculate entitlement ceiling, current accrual, holiday taken, and balance.
6. Print results and the exclusion log; displayed hours are rounded up to half-hours.

The GUI supplies the financial year and payroll cutoff date.
config.settings.DEBUG_MODE selects test or live employee and payroll data.
Financial years run from 1 April to 31 March.
"""

import math
import sqlite3
from contextlib import closing
from datetime import date, datetime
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
DEFAULT_ANNUAL_ENTITLEMENT_HOURS = 224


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


def round_up_to_half_hour(hours):
    """Round displayed hours up to the next half-hour without float noise.

    Remove insignificant floating-point errors before rounding.
    Internal calculations keep their original precision.
    """
    hours = round(hours, 8)
    return math.ceil(hours * 2) / 2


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


def find_overlapping_special_case(
    employee_name,
    special_case_periods,
    reference_fy_start,
    reference_fy_end,
    current_fy_start,
    current_fy_end,
):
    for case in special_case_periods:

        if case["name"] != employee_name:
            continue

        if (
            overlap_days(
                case["start_date"],
                case["end_date"],
                reference_fy_start,
                reference_fy_end,
            )
            or overlap_days(
                case["start_date"],
                case["end_date"],
                current_fy_start,
                current_fy_end,
            )
        ):
            return case

    return None


def calculate_employee_ytd_results(
    financial_year_start_year,
    payroll_cutoff_date,
):
    """Calculate YTD results for the selected financial year and cutoff date.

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

    use_test_data = settings.DEBUG_MODE

    reference_fy_start, reference_fy_end = get_financial_year_dates(
        financial_year_start_year - 1
    )

    employee_details_list = load_employee_data(
        test_data=use_test_data
    )

    known_employee_names = {
        employee["name"]
        for employee in employee_details_list
    }

    records = [
        payroll_record
        for payroll_record in load_payroll_records(
            use_test_data,
            payroll_cutoff_date,
        )
        if payroll_record["name"] in known_employee_names
    ]

    special_case_periods = load_special_case_periods()

    employee_results = []
    excluded_employee_log = []

    for employee in employee_details_list:

        employee_name = employee["name"]

        start_date = date.fromisoformat(employee["start_date"])

        leaving_date_value = (
            employee.get("date_left")
            or employee.get("end_date")
        )

        recorded_end_date = (
            date.fromisoformat(leaving_date_value)
            if leaving_date_value
            else date.max
        )

        # A future leaving date is not a completed leaver yet. The employee
        # remains active until the selected payroll cutoff reaches that date.
        has_left = recorded_end_date <= payroll_cutoff_date

        # For calculations up to the selected cutoff, do not count future
        # employment days that have not happened yet.
        end_date = min(recorded_end_date, payroll_cutoff_date)

        contracted_weekly_hours = employee.get(
            "contracted_weekly_hours"
        )

        case = find_overlapping_special_case(
            employee_name,
            special_case_periods,
            reference_fy_start,
            reference_fy_end,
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

        # For current employees, calculate to the normal cutoff.
        # For leavers, calculate their final figures within the
        # financial year in which they left.
        if has_left:

            employee_fy_start_year = (
                end_date.year
                if end_date.month >= 4
                else end_date.year - 1
            )

            calculation_fy_start, calculation_fy_end = (
                get_financial_year_dates(employee_fy_start_year)
            )

            calculation_end_date = min(
                end_date,
                calculation_fy_end,
            )

        else:

            calculation_fy_start = current_fy_start
            calculation_fy_end = current_fy_end
            calculation_end_date = payroll_cutoff_date

        # Current employees use the normal reference year for the
        # current tracker year.
        #
        # Leavers use the year before their final employment year,
        # so leaving does not make them lose the snapshot method
        # simply because the global reference year happens to be
        # after their leaving date.
        if has_left:

            employee_reference_fy_start, employee_reference_fy_end = (
                get_financial_year_dates(
                    calculation_fy_start.year - 1
                )
            )

        else:

            employee_reference_fy_start = reference_fy_start
            employee_reference_fy_end = reference_fy_end

        employed_on_reference_fy_start = (
            start_date <= employee_reference_fy_start <= end_date
        )

        days_employed_in_reference_fy = overlap_days(
            start_date,
            end_date,
            employee_reference_fy_start,
            employee_reference_fy_end,
        )

        reference_fy_effective_hours = 0.0
        reference_fy_holiday_hours = 0.0
        calculation_fy_effective_hours = 0.0
        estimated_holiday_taken_hours = 0.0

        # PIPELINE STEP 4:
        # Assign each complete payroll record to its named payroll month.
        # The cutoff month determines the financial year;
        # do not split figures across dates.
        for payroll_record in records:

            if payroll_record["name"] != employee_name:
                continue

            payroll_fy_start_year = (
                payroll_record["financial_year_start_year"]
            )

            if payroll_fy_start_year == employee_reference_fy_start.year:

                reference_fy_effective_hours += (
                    payroll_record["normal_effective_hours"]
                )

                reference_fy_holiday_hours += (
                    payroll_record["estimated_holiday_hours"]
                )

            if payroll_fy_start_year == calculation_fy_start.year:

                calculation_fy_effective_hours += (
                    payroll_record["normal_effective_hours"]
                )

                estimated_holiday_taken_hours += (
                    payroll_record["estimated_holiday_hours"]
                )

        # PIPELINE STEP 5:
        # Calculate the true average weekly hours, without overwriting it
        # with contracted hours or the 48-hour cap.
        #
        # Use the employee's reference financial-year average when they
        # worked in it. If they have no employment in that year, fall back
        # to their final/current calculation-year average.
        if days_employed_in_reference_fy:

            weeks_in_average_period = (
                days_employed_in_reference_fy / 7
            )

            # Holiday weeks stay in the averaging period, so holiday hours
            # must be counted too. Otherwise taking leave lowers next
            # year's entitlement. The 12.07% accrual still uses worked
            # hours only.
            hours_for_average = (
                reference_fy_effective_hours
                + reference_fy_holiday_hours
            )

        else:

            days_in_average_period = overlap_days(
                start_date,
                end_date,
                calculation_fy_start,
                calculation_end_date,
            )

            weeks_in_average_period = (
                days_in_average_period / 7
            )

            hours_for_average = (
                calculation_fy_effective_hours
                + estimated_holiday_taken_hours
            )

        effective_average_weekly_hours = (
            hours_for_average / weeks_in_average_period
            if weeks_in_average_period
            else 0.0
        )

        # Employees who were employed at the start of the reference
        # financial year use that year's actual average as their snapshot.
        # Current contracted hours must not override that snapshot.
        # Everyone else uses the accrual method for the current FY.
        accrual_based = not employed_on_reference_fy_start

        full_year_contractual_entitlement = (
            effective_average_weekly_hours * ANNUAL_HOLIDAY_WEEKS
        )

        # Leavers receive their final contractual entitlement
        # prorated to their leaving date.
        days_in_financial_year = (
            (calculation_fy_end - calculation_fy_start).days + 1
        )

        days_entitled_in_period = overlap_days(
            start_date,
            calculation_end_date,
            calculation_fy_start,
            calculation_fy_end,
        )

        if has_left:

            contractual_yearly_entitlement_hours = (
                full_year_contractual_entitlement
                * days_entitled_in_period
                / days_in_financial_year
            )

        else:

            contractual_yearly_entitlement_hours = (
                full_year_contractual_entitlement
            )

        # Accrual-based employees earn 12.07% of effective hours
        # in the relevant period.
        accrued_holiday_before_cap = (
            calculation_fy_effective_hours * HOLIDAY_ACCRUAL_RATE
        )

        # Accrual is based on actual effective hours worked in the
        # calculation financial year. Do not cap it at contractual
        # snapshot entitlement: accrual-based employees do not use that
        # snapshot entitlement as their annual limit.
        current_fy_accrued_holiday = accrued_holiday_before_cap

        tracker_entitlement_hours = (
            current_fy_accrued_holiday
            if accrual_based
            else contractual_yearly_entitlement_hours
        )

        remaining_holiday_hours = (
            tracker_entitlement_hours
            - estimated_holiday_taken_hours
        )

        # Keep all values unrounded here.
        # Rounding is only for display.
        employee_results.append({
            "name": employee_name,
            "has_left": has_left,
            "date_left": (
                None
                if not has_left
                else end_date.isoformat()
            ),
            "effective_average_weekly_hours": (
                effective_average_weekly_hours
            ),
            "contracted_weekly_hours": contracted_weekly_hours,
            "contractual_yearly_entitlement_hours": (
                contractual_yearly_entitlement_hours
            ),
            "current_fy_accrued_holiday": (
                current_fy_accrued_holiday
            ),
            "estimated_holiday_taken_hours": (
                estimated_holiday_taken_hours
            ),
            "tracker_entitlement_hours": tracker_entitlement_hours,
            "remaining_holiday_hours": remaining_holiday_hours,
            "employed_at_reference_fy_start": (
                employed_on_reference_fy_start
            ),
            "accrual_based": accrual_based,
        })

    return employee_results, excluded_employee_log


def main():
    """Allow the engine to be run directly using today's date."""

    today = date.today()

    financial_year_start_year = (
        today.year
        if today.month >= 4
        else today.year - 1
    )

    payroll_cutoff_date = today

    employee_results, excluded_employee_log = (
        calculate_employee_ytd_results(
            financial_year_start_year=financial_year_start_year,
            payroll_cutoff_date=payroll_cutoff_date,
        )
    )

    use_test_data = settings.DEBUG_MODE

    selected_database = (
        TEST_DATABASE_PATH
        if use_test_data
        else REAL_DATABASE_PATH
    )

    print(
        f"Data source: "
        f"{'TEST' if use_test_data else 'REAL PAYROLL'} "
        f"({selected_database})"
    )

    print(
        f"Financial year: {financial_year_start_year}-04-01 "
        f"to {financial_year_start_year + 1}-03-31"
    )

    print(f"Payroll cutoff date: {payroll_cutoff_date}")
    print()

    for employee in employee_results:

        contracted_hours = employee["contracted_weekly_hours"]

        contracted_hours_text = (
            "not provided"
            if contracted_hours is None
            else f"{contracted_hours:g}h/week"
        )

        print(
            f'{employee["name"]}:\n'
            f'  Has left: {employee["has_left"]}'
            + (
                f' (date left: {employee["date_left"]})'
                if employee["has_left"]
                else ''
            )
            + '\n'
            f'  Effective average weekly hours: '
            f'{round_up_to_half_hour(employee["effective_average_weekly_hours"]):.1f}h\n'
            f'  Contracted weekly hours: {contracted_hours_text}\n'
            f'  Contractual entitlement for relevant period: '
            f'{round_up_to_half_hour(employee["contractual_yearly_entitlement_hours"]):.1f}h\n'
            f'  Accrued holiday: '
            f'{round_up_to_half_hour(employee["current_fy_accrued_holiday"]):.1f}h\n'
            f'  Tracker entitlement: '
            f'{round_up_to_half_hour(employee["tracker_entitlement_hours"]):.1f}h\n'
            f'  Holidays taken: '
            f'{round_up_to_half_hour(employee["estimated_holiday_taken_hours"]):.1f}h\n'
            f'  Holiday remaining: '
            f'{round_up_to_half_hour(employee["remaining_holiday_hours"]):.1f}h\n'
            f'  Accrual-based: {employee["accrual_based"]}'
        )

    if excluded_employee_log:

        print("\nExcluded / special-case log:")

        for item in excluded_employee_log:

            print(
                f'{item["name"]}: {item["reason"]} '
                f'({item["start_date"]} to '
                f'{item["end_date"] or "ongoing"})'
            )


if __name__ == "__main__":
    main()
