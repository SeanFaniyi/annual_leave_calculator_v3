
from __future__ import annotations

import json
import random
import sqlite3
from calendar import monthrange
from datetime import date, datetime, timedelta
from pathlib import Path


# Keep test_employee_info.json beside this script.
# The test database is rebuilt beside this script every time it runs.

BASE_DIR = Path(__file__).resolve().parent
JSON_PATH = BASE_DIR / "test_employee_info.json"
DB_PATH = BASE_DIR / "test.db"


SCHEMA = """
PRAGMA foreign_keys = ON;

CREATE TABLE payroll_months (
    id INTEGER PRIMARY KEY,
    cutoff_date TEXT NOT NULL UNIQUE
);

CREATE TABLE payroll_records (
    id INTEGER PRIMARY KEY,
    payroll_month_id INTEGER NOT NULL,
    employee_name TEXT NOT NULL,
    total_payments REAL NOT NULL,
    holiday_pay REAL NOT NULL,
    normal_pay REAL NOT NULL,
    expected_rate REAL NOT NULL,
    effective_hours REAL NOT NULL,
    FOREIGN KEY (payroll_month_id)
        REFERENCES payroll_months(id)
        ON DELETE CASCADE
);
"""


def parse_iso_date(value: str) -> date:
    return date.fromisoformat(value)


def parse_dmy_date(value: str) -> date:
    return datetime.strptime(value, "%d-%m-%Y").date()


def iter_months(start: date, end: date):
    year, month = start.year, start.month

    while (year, month) <= (end.year, end.month):
        yield year, month

        if month == 12:
            year, month = year + 1, 1
        else:
            month += 1


def build_cutoffs(
    dataset_start: date,
    dataset_end: date,
    cutoff_day: int,
    cutoff_variance: int,
    seed: int,
) -> list[date]:

    rng = random.Random(seed)
    cutoffs = []

    for year, month in iter_months(dataset_start, dataset_end):
        last_day = monthrange(year, month)[1]

        day = max(
            1,
            min(
                last_day,
                cutoff_day + rng.randint(-cutoff_variance, cutoff_variance)
            )
        )

        cutoff = max(
            dataset_start,
            min(dataset_end, date(year, month, day))
        )

        if cutoffs and cutoff <= cutoffs[-1]:
            raise ValueError(
                f"Generated non-increasing payroll cutoff: {cutoff}"
            )

        cutoffs.append(cutoff)

    return cutoffs


def get_periods(cutoffs: list[date]) -> list[tuple[date, date]]:
    """Match production: prior cutoff + 1 through current cutoff."""

    periods = []
    previous_cutoff = None

    for cutoff in cutoffs:

        if previous_cutoff is None:
            start = cutoff - timedelta(days=29)
        else:
            start = previous_cutoff + timedelta(days=1)

        periods.append((start, cutoff))
        previous_cutoff = cutoff

    return periods


def employment_overlap(
    employee: dict,
    period_start: date,
    period_end: date,
) -> tuple[date, date] | None:

    employment = employee["employment"]

    join_date = parse_iso_date(employment["start"])

    leave_date = (
        parse_iso_date(employment["end"])
        if employment.get("end")
        else None
    )

    active_start = max(period_start, join_date)

    active_end = (
        min(period_end, leave_date)
        if leave_date
        else period_end
    )

    if active_start > active_end:
        return None

    return active_start, active_end


def rate_schedule(employee: dict) -> list[tuple[date, float]]:
    """Initial rate starts on employment start; changes use DD-MM-YYYY."""

    schedule = [
        (
            parse_iso_date(employee["employment"]["start"]),
            float(employee["rate"]["initial"]),
        )
    ]

    for change in employee["rate"].get("changes", []):
        schedule.append(
            (
                parse_dmy_date(change["date"]),
                float(change["rate"]),
            )
        )

    schedule.sort(key=lambda item: item[0])

    collapsed = []

    for effective_date, rate in schedule:

        if collapsed and collapsed[-1][0] == effective_date:
            raise ValueError(
                f"{employee['name']}: multiple rates effective on "
                f"{effective_date:%d-%m-%Y}"
            )

        collapsed.append((effective_date, rate))

    return collapsed


def rate_on_date(employee: dict, target_date: date) -> float:

    applicable = None

    for effective_date, rate in rate_schedule(employee):

        if effective_date <= target_date:
            applicable = rate
        else:
            break

    if applicable is None:
        raise ValueError(
            f"{employee['name']}: no rate defined for {target_date.isoformat()}"
        )

    return applicable


def weighted_average_rate(
    employee: dict,
    active_start: date,
    active_end: date,
) -> float:
    """Day-weight the rate for each date the employee was employed."""

    if active_start > active_end:
        return 0.0

    schedule = rate_schedule(employee)

    total_days = (active_end - active_start).days + 1
    weighted_total = 0.0

    for index, (rate_start, rate_value) in enumerate(schedule):

        if index + 1 < len(schedule):
            rate_end = schedule[index + 1][0] - timedelta(days=1)
        else:
            rate_end = active_end

        overlap_start = max(active_start, rate_start)
        overlap_end = min(active_end, rate_end)

        if overlap_start <= overlap_end:

            days_at_rate = (
                (overlap_end - overlap_start).days + 1
            )

            weighted_total += days_at_rate * rate_value

    return weighted_total / total_days


def holiday_entries(employee: dict) -> list[tuple[date, float]]:

    return [
        (
            parse_dmy_date(item["date"]),
            float(item["hours"]),
        )
        for item in employee.get("holiday", {}).get("entries", [])
    ]


def validate(data: dict) -> tuple[date, date]:

    for key in ("dataset", "payroll", "employees"):
        if key not in data:
            raise ValueError(f"Missing required JSON section: {key}")

    dataset_start = parse_iso_date(data["dataset"]["start_date"])
    dataset_end = parse_iso_date(data["dataset"]["end_date"])

    if dataset_start > dataset_end:
        raise ValueError(
            "dataset.start_date must not be after dataset.end_date"
        )

    payroll = data["payroll"]

    if not 1 <= int(payroll["cutoff_day"]) <= 31:
        raise ValueError(
            "payroll.cutoff_day must be between 1 and 31"
        )

    if int(payroll["cutoff_variance"]) < 0:
        raise ValueError(
            "payroll.cutoff_variance cannot be negative"
        )

    employees = data["employees"]

    if not employees:
        raise ValueError("At least one employee must be configured")

    names = [employee["name"] for employee in employees]

    if len(names) != len(set(names)):
        raise ValueError("Employee names must be unique")

    for employee in employees:

        name = employee["name"]

        join_date = parse_iso_date(
            employee["employment"]["start"]
        )

        leave_date = (
            parse_iso_date(employee["employment"]["end"])
            if employee["employment"].get("end")
            else None
        )

        if join_date > dataset_end:
            raise ValueError(f"{name}: starts after the dataset ends")

        if leave_date and leave_date < join_date:
            raise ValueError(
                f"{name}: employment end is before employment start"
            )

        average = float(employee["hours"]["average"])
        deviation = float(employee["hours"]["deviation"])

        if average <= 0 or deviation < 0 or deviation >= average:
            raise ValueError(
                f"{name}: invalid average/deviation hours configuration"
            )

        if float(employee["rate"]["initial"]) <= 0:
            raise ValueError(
                f"{name}: initial rate must be positive"
            )

        seen_rate_dates = set()

        for change in employee["rate"].get("changes", []):

            change_date = parse_dmy_date(change["date"])
            change_rate = float(change["rate"])

            if change_rate <= 0:
                raise ValueError(
                    f"{name}: rate on {change_date:%d-%m-%Y} must be positive"
                )

            if change_date < join_date:
                raise ValueError(
                    f"{name}: rate change on {change_date:%d-%m-%Y} "
                    "is before employment starts"
                )

            if leave_date and change_date > leave_date:
                raise ValueError(
                    f"{name}: rate change on {change_date:%d-%m-%Y} "
                    "is after employment ends"
                )

            if not dataset_start <= change_date <= dataset_end:
                raise ValueError(
                    f"{name}: rate change on {change_date:%d-%m-%Y} "
                    "is outside the dataset"
                )

            if change_date in seen_rate_dates:
                raise ValueError(
                    f"{name}: duplicate rate change date "
                    f"{change_date:%d-%m-%Y}"
                )

            seen_rate_dates.add(change_date)

        # Validate rate ordering and conflicts with the initial rate date.
        rate_schedule(employee)

        seen_holiday_dates = set()

        for holiday_date, holiday_hours in holiday_entries(employee):

            if not dataset_start <= holiday_date <= dataset_end:
                raise ValueError(
                    f"{name}: holiday {holiday_date:%d-%m-%Y} "
                    "is outside the dataset"
                )

            if holiday_date < join_date:
                raise ValueError(
                    f"{name}: holiday {holiday_date:%d-%m-%Y} "
                    "is before employment starts"
                )

            if leave_date and holiday_date > leave_date:
                raise ValueError(
                    f"{name}: holiday {holiday_date:%d-%m-%Y} "
                    "is after employment ends"
                )

            if holiday_date in seen_holiday_dates:
                raise ValueError(
                    f"{name}: duplicate holiday date "
                    f"{holiday_date:%d-%m-%Y}"
                )

            if holiday_hours <= 0:
                raise ValueError(
                    f"{name}: holiday hours must be positive on "
                    f"{holiday_date:%d-%m-%Y}"
                )

            seen_holiday_dates.add(holiday_date)

    return dataset_start, dataset_end


def generate_monthly_hours(
    employee: dict,
    active_fraction: float,
    rng: random.Random,
) -> float:

    average = float(employee["hours"]["average"])
    deviation = int(employee["hours"]["deviation"])

    return max(
        0.0,
        (average + rng.randint(-deviation, deviation)) * active_fraction,
    )


def populate(
    seed: int | None = None,
    json_path: Path = JSON_PATH,
    db_path: Path = DB_PATH,
) -> dict:
    """
    Rebuild the disposable test database using the supplied random seed.

    The employee profiles stay fixed. The seed only changes generated payroll
    cutoffs and monthly hours.
    """

    data = json.loads(
        json_path.read_text(encoding="utf-8")
    )

    dataset_start, dataset_end = validate(data)

    # Use the supplied seed, or the standard seed in the JSON file.
    if seed is None:
        seed = int(data["dataset"]["seed"])
    else:
        seed = int(seed)

    cutoffs = build_cutoffs(
        dataset_start,
        dataset_end,
        int(data["payroll"]["cutoff_day"]),
        int(data["payroll"]["cutoff_variance"]),
        seed,
    )

    periods = get_periods(cutoffs)

    # Separate random generator for monthly hours.
    hours_rng = random.Random(seed)

    holidays = {
        employee["name"]: holiday_entries(employee)
        for employee in data["employees"]
    }

    db_path = Path(db_path).resolve()
    db_path.parent.mkdir(parents=True, exist_ok=True)

    # The test database is disposable, so rebuild it from scratch.
    # If Windows reports that it is in use, another process still has it open.
    if db_path.exists():

        try:
            db_path.unlink()

        except PermissionError as error:
            raise PermissionError(
                f"Cannot replace {db_path} because another process "
                "is using it. Close the calculator, database viewers, "
                "or any other Python test process that may have the "
                "test database open."
            ) from error

    connection = None

    record_count = 0
    allocated_holiday_hours = 0.0

    try:

        connection = sqlite3.connect(db_path)

        connection.execute("PRAGMA foreign_keys = ON")

        connection.executescript(SCHEMA)

        for cutoff, (period_start, period_end) in zip(cutoffs, periods):

            cursor = connection.execute(
                "INSERT INTO payroll_months (cutoff_date) VALUES (?)",
                (cutoff.isoformat(),),
            )

            payroll_month_id = cursor.lastrowid

            for employee in data["employees"]:

                overlap = employment_overlap(
                    employee,
                    period_start,
                    period_end,
                )

                if overlap is None:
                    continue

                active_start, active_end = overlap

                period_days = (
                    (period_end - period_start).days + 1
                )

                active_days = (
                    (active_end - active_start).days + 1
                )

                active_fraction = active_days / period_days

                period_holidays = [
                    (day, hours)
                    for day, hours in holidays[employee["name"]]
                    if period_start <= day <= period_end
                ]

                holiday_hours = sum(
                    hours for _, hours in period_holidays
                )

                generated_hours = generate_monthly_hours(
                    employee,
                    active_fraction,
                    hours_rng,
                )

                # Preserve explicitly recorded holiday hours, even when a
                # starter/leaver has a short active period in this payroll.
                total_hours = max(
                    generated_hours,
                    holiday_hours,
                )

                normal_hours = max(
                    0.0,
                    total_hours - holiday_hours,
                )

                expected_rate = weighted_average_rate(
                    employee,
                    active_start,
                    active_end,
                )

                holiday_pay = round(
                    sum(
                        hours * rate_on_date(employee, holiday_date)
                        for holiday_date, hours in period_holidays
                    ),
                    2,
                )

                normal_pay = round(
                    normal_hours * expected_rate,
                    2,
                )

                total_payments = round(
                    normal_pay + holiday_pay,
                    2,
                )

                effective_hours = round(
                    normal_pay / expected_rate
                    if expected_rate
                    else 0.0,
                    2,
                )

                connection.execute(
                    """
                    INSERT INTO payroll_records (
                        payroll_month_id,
                        employee_name,
                        total_payments,
                        holiday_pay,
                        normal_pay,
                        expected_rate,
                        effective_hours
                    ) VALUES (?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        payroll_month_id,
                        employee["name"],
                        total_payments,
                        holiday_pay,
                        normal_pay,
                        expected_rate,
                        effective_hours,
                    ),
                )

                record_count += 1
                allocated_holiday_hours += holiday_hours

        connection.commit()

    except Exception:

        if connection is not None:
            connection.rollback()

        raise

    finally:

        # Always release SQLite's file handle before the test runner
        # rebuilds this database for its repeatability check.
        if connection is not None:
            connection.close()

    rate_change_count = sum(
        len(employee["rate"].get("changes", []))
        for employee in data["employees"]
    )

    # Return the information expected by test_runner.py.
    summary = {
        "database_path": str(db_path),
        "employee_count": len(data["employees"]),
        "payroll_month_count": len(cutoffs),
        "payroll_record_count": record_count,
        "rate_change_count": rate_change_count,
        "holiday_hours_allocated": allocated_holiday_hours,
        "dataset_start": dataset_start.isoformat(),
        "dataset_end": dataset_end.isoformat(),
        "seed": seed,
    }

    print(f"Created: {db_path}")
    print(f"Payroll months: {len(cutoffs)}")
    print(f"Payroll records: {record_count}")
    print(f"Employees configured: {len(data['employees'])}")
    print(f"Rate changes: {rate_change_count}")
    print(f"Holiday hours allocated: {allocated_holiday_hours:g}")
    print(f"Date range: {dataset_start} -> {dataset_end}")

    return summary


def main() -> None:
    populate()


if __name__ == "__main__":
    main()
