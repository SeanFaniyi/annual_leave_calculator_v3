from leave.leave_models import (
    LeaveSnapshot,
    EmployeeSummary
)


ENTITLEMENT_FACTOR = 5.6


def calculate_average_monthly_hours(
        payroll_records
):
    """
    Calculate average monthly hours.
    """

    pass


def calculate_average_weekly_hours(
        payroll_records
):
    """
    Calculate average weekly hours.
    """

    pass


def calculate_entitlement_hours(
        average_weekly_hours
):
    """
    Avg Weekly Hours * 5.6
    """

    return (
        average_weekly_hours
        * ENTITLEMENT_FACTOR
    )


def build_leave_snapshot(
        employee_name,
        snapshot_date,
        payroll_records,
        carry_over_hours=0
):
    """
    Build final leave snapshot.
    """

    pass


def build_employee_summary(
        employee_name,
        payroll_records,
        carry_over_hours=0
):
    """
    Build debugging summary.
    """

    pass