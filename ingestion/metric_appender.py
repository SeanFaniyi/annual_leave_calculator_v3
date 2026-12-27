
from datetime import datetime, timedelta
import sqlite3

import pandas

from database.month_handler import get_database_path
from ui.signals import log_msg_bus


def append_metrics(staff_dict, payroll_end_date, db_path=None):
    """
    Calculate payroll metrics for each employee and append them
    to their existing employee records.

    Each employee should contain:
        employee[0] = configuration data
        employee[1] = imported payroll data
        employee[2] = calculated metrics (added by this function)
    """

    # Work out which dates this payroll import covers.
    period_start, period_end = determine_payroll_period(
        payroll_end_date,
        db_path
    )

    print(f"\nPayroll Period: {period_start} -> {period_end}")

    # Process each employee separately.
    for employee_name, employee_records in staff_dict.items():

        # We need both configuration and payroll data to calculate metrics.
        # Skip employees who do not have both records.
        if len(employee_records) < 2:
            continue

        employee_config = employee_records[0]
        payroll_data = employee_records[1]

        # Calculate the employee's average hourly rate for this period.
        # This accounts for any pay rises that happened during the period.
        expected_rate = calculate_expected_rate(
            employee_config,
            period_start,
            period_end
        )

        # Separate holiday pay from normal pay so it is not counted
        # as ordinary working hours.
        holiday_pay = verify_float(
            payroll_data.get("Holiday (R1) Pay", 0)
        )

        total_pay = verify_float(payroll_data["Total Payments"])
        normal_pay = total_pay - holiday_pay

        warn_about_rate(
            employee_name,
            employee_config,
            total_pay,
            expected_rate,
            period_start,
            period_end
        )

        # Convert normal pay into effective hours.
        # If the expected rate is zero, avoid dividing by zero.
        try:
            effective_hours = normal_pay / expected_rate
        except ZeroDivisionError:
            effective_hours = 0

        # Store the calculated values together.
        calculated_metrics = {
            "expected_rate": round(expected_rate, 2),
            "holiday_pay": round(holiday_pay, 2),
            "normal_pay": round(normal_pay, 2),
            "effective_hours": round(effective_hours, 2)
        }

        # Add the metrics as the employee's third record.
        employee_records.append(calculated_metrics)

    return staff_dict


def determine_payroll_period(payroll_end_date, db_path=None):
    """
    Determine the start and end dates for the payroll period.

    Find the latest stored cutoff strictly earlier than this payroll end
    date. This supports historical imports even when later months already
    exist in the database.

    If no earlier cutoff exists, assume a 30-day period.
    """

    # Use the same database that the month will be saved to.
    if db_path is None:
        db_path = get_database_path()

    connection = sqlite3.connect(db_path)
    cursor = connection.cursor()

    # Find the most recent payroll cutoff BEFORE this import's end date.
    # The database may already contain later months when historical payroll
    # is imported, so the absolute latest cutoff is not necessarily relevant.
    cursor.execute("""
        SELECT cutoff_date
        FROM payroll_months
        WHERE cutoff_date < ?
        ORDER BY cutoff_date DESC
        LIMIT 1
    """, (payroll_end_date.isoformat(),))

    previous_payroll = cursor.fetchone()
    connection.close()

    # First payroll import: use the supplied end date and assume
    # the period covers 30 calendar days.
    if previous_payroll is None:
        print("No previous cutoff date in payroll")
        period_start = payroll_end_date - timedelta(days=29)

    else:
        previous_cutoff_date = datetime.strptime(
            previous_payroll[0],
            "%Y-%m-%d"
        ).date()

        # Start immediately after the previous payroll period ended.
        period_start = previous_cutoff_date + timedelta(days=1)

    return period_start, payroll_end_date


def warn_about_rate(
    employee_name,
    config,
    total_pay,
    expected_rate,
    period_start,
    period_end
):
    """Warn when pay cannot be converted into hours correctly."""

    if total_pay == 0:
        return

    if expected_rate == 0:
        log_msg_bus.critical(
            f"{employee_name}: paid £{total_pay:,.2f} but has no pay rate "
            f"for {period_start} to {period_end}. This will save as "
            "0 hours. Check their rates, join date and leave date."
        )
        return

    rate_dates = [
        pandas.to_datetime(config[f"R{number} Date"]).date()
        for number in range(1, 4)
        if not pandas.isna(config[f"R{number} Date"])
        and not pandas.isna(config[f"R{number} Rate"])
    ]

    first_paid_day = max(
        period_start,
        pandas.to_datetime(config["Join Date"]).date()
    )

    # Days before the first rate count as £0, which inflates the hours.
    if min(rate_dates) > first_paid_day:
        log_msg_bus.critical(
            f"{employee_name}: first pay rate starts {min(rate_dates)}, "
            f"after {first_paid_day}. Their hours will be too high."
        )


def calculate_expected_rate(config, period_start, period_end):
    """
    Calculate the employee's weighted average hourly rate
    across the payroll period.

    Supports R1, R2 and R3 rates, including employees who:
        - Joined part-way through the payroll period.
        - Received a pay rise during the payroll period.
        - Have historical or future rate entries.
    """

    # Only count days when the employee was employed.
    # Leave Date is inclusive: the employee remains employed on that day.
    join_date = pandas.to_datetime(config["Join Date"]).date()
    leave_date_value = config.get("Leave Date")

    leave_date_is_blank = (
        leave_date_value is None
        or (
            isinstance(leave_date_value, str)
            and leave_date_value.strip() == ""
        )
        or pandas.isna(leave_date_value)
    )

    leave_date = (
        None
        if leave_date_is_blank
        else pandas.to_datetime(leave_date_value).date()
    )

    effective_period_start = max(period_start, join_date)
    effective_period_end = (
        min(period_end, leave_date)
        if leave_date is not None
        else period_end
    )

    # The employee was not employed at any point in this payroll period.
    if effective_period_start > effective_period_end:
        return 0

    # Collect all valid hourly rate changes.
    rate_changes = []

    for rate_number in range(1, 4):
        rate_date_column = f"R{rate_number} Date"
        rate_value_column = f"R{rate_number} Rate"

        rate_date = config[rate_date_column]
        rate_value = config[rate_value_column]

        # Ignore rate entries that are incomplete.
        if pandas.isna(rate_date) or pandas.isna(rate_value):
            continue

        rate_changes.append((
            pandas.to_datetime(rate_date).date(),
            float(rate_value)
        ))

    # No usable rates means we cannot calculate an expected rate.
    if not rate_changes:
        return 0

    # Process rate changes in date order.
    rate_changes.sort(key=lambda rate: rate[0])

    total_employed_days = (
        effective_period_end - effective_period_start
    ).days + 1

    weighted_rate_total = 0

    for index, (rate_start_date, hourly_rate) in enumerate(rate_changes):

        # A rate remains active until the day before the next rate begins.
        if index < len(rate_changes) - 1:
            next_rate_start_date = rate_changes[index + 1][0]
            rate_end_date = next_rate_start_date - timedelta(days=1)

        else:
            # The final rate remains active until the payroll period ends.
            rate_end_date = effective_period_end

        # Restrict this rate's dates to the employee's actual employment period.
        overlap_start = max(effective_period_start, rate_start_date)
        overlap_end = min(effective_period_end, rate_end_date)

        # This rate did not apply during the payroll period.
        if overlap_start > overlap_end:
            continue

        # Count both the first and last day of the rate period.
        overlap_days = (overlap_end - overlap_start).days + 1

        weighted_rate_total += overlap_days * hourly_rate

    # Protect against an invalid or empty period.
    if total_employed_days <= 0:
        return 0

    return weighted_rate_total / total_employed_days


def verify_float(value):
    """
    Convert a value into a float.

    Missing values, NaN and blank strings are treated as zero.
    """

    if pandas.isna(value):
        return 0

    if isinstance(value, str) and value.strip() == "":
        return 0

    return float(value)
