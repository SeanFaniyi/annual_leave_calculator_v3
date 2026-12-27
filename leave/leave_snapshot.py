from datetime import date
import sqlite3

DB_PATH = "database/payroll.db"

ENTITLEMENT_FACTOR = 5.6


def get_employee_records(
        employee_name,
        db_path=DB_PATH
):

    conn = sqlite3.connect(db_path)

    conn.row_factory = sqlite3.Row

    try:

        cursor = conn.cursor()

        cursor.execute("""
            SELECT

                pm.cutoff_date,

                pr.employee_name,

                pr.effective_hours

            FROM payroll_records pr

            JOIN payroll_months pm

                ON pm.id =
                pr.payroll_month_id

            WHERE
                pr.employee_name = ?

            ORDER BY
                pm.cutoff_date ASC
        """, (
            employee_name,
        ))

        return cursor.fetchall()

    finally:

        conn.close()


def get_employee_exceptions(
        employee_name
):
    """
    TODO

    Load from
    Staff Exceptions sheet.
    """

    return []


def month_is_excluded(
        cutoff_date,
        exceptions
):

    for exception in exceptions:

        start_date = (
            exception["start_date"]
        )

        end_date = (
            exception["end_date"]
        )

        if (
            start_date
            <= cutoff_date
            <= end_date
        ):

            return True

    return False


def collect_qualifying_months(
        employee_name,
        snapshot_date,
        months_required=12,
        db_path=DB_PATH
):

    records = (
        get_employee_records(
            employee_name,
            db_path
        )
    )

    exceptions = (
        get_employee_exceptions(
            employee_name
        )
    )

    qualifying_months = []

    excluded_months = []

    for record in reversed(
        records
    ):

        cutoff_date = (
            date.fromisoformat(
                record[
                    "cutoff_date"
                ]
            )
        )

        if cutoff_date >= snapshot_date:
            continue

        if month_is_excluded(
                cutoff_date,
                exceptions
        ):

            excluded_months.append(
                record
            )

            continue

        qualifying_months.append(
            record
        )

        if (
            len(
                qualifying_months
            )
            >= months_required
        ):

            break

    return (
        qualifying_months,
        excluded_months
    )


def calculate_average_monthly_hours(
        qualifying_months
):

    if len(
            qualifying_months
    ) == 0:

        return 0

    total_hours = sum(

        record[
            "effective_hours"
        ]

        for record
        in qualifying_months
    )

    return (
        total_hours
        /
        len(
            qualifying_months
        )
    )


def calculate_average_weekly_hours(
        qualifying_months
):

    if len(
            qualifying_months
    ) == 0:

        return 0

    total_hours = sum(

        record[
            "effective_hours"
        ]

        for record
        in qualifying_months
    )

    average_monthly = (
        total_hours
        /
        len(
            qualifying_months
        )
    )

    return (
        average_monthly
        * 12
        / 52
    )


def calculate_entitlement_hours(
        average_weekly_hours
):

    return (
        average_weekly_hours
        *
        ENTITLEMENT_FACTOR
    )


def build_snapshot(
        employee_name,
        snapshot_date,
        carry_over=0,
        db_path=DB_PATH
):

    qualifying_months, excluded_months = (
        collect_qualifying_months(
            employee_name,
            snapshot_date,
            db_path=db_path
        )
    )

    average_weekly_hours = (
        calculate_average_weekly_hours(
            qualifying_months
        )
    )

    entitlement_hours = (
        calculate_entitlement_hours(
            average_weekly_hours
        )
    )

    total_available = (
        entitlement_hours
        + carry_over
    )

    return {

        "employee_name":
            employee_name,

        "snapshot_date":
            snapshot_date,

        "months_found":
            len(
                qualifying_months
            ),

        "excluded_months":
            len(
                excluded_months
            ),

        "average_weekly_hours":
            round(
                average_weekly_hours,
                2
            ),

        "entitlement_hours":
            round(
                entitlement_hours,
                2
            ),

        "carry_over":
            round(
                carry_over,
                2
            ),

        "total_available":
            round(
                total_available,
                2
            )
    }

snapshot = build_snapshot(
    employee_name=
    "Jane SalariedOT",

    snapshot_date=
    date(
        2026,
        4,
        1
    ),

    db_path=TEST_DB
)

print(snapshot)