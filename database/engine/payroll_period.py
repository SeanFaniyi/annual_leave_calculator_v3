from datetime import datetime, timedelta
import sqlite3
from pathlib import Path

BASE_DIR = Path(__file__).parent
DB_PATH = BASE_DIR / "database" / "payroll.db"
def determine_payroll_period(
        payroll_end_date,
        db_path=DB_PATH
):
    """
    Determine payroll period based on the
    cutoff date immediately before the
    supplied payroll_end_date.

    This means imports can occur in any
    order and months can be re-imported
    safely.
    """

    conn = sqlite3.connect(db_path)

    try:

        cursor = conn.cursor()

        cursor.execute("""
            SELECT cutoff_date
            FROM payroll_months
            WHERE cutoff_date < ?
            ORDER BY cutoff_date DESC
            LIMIT 1
        """, (
            payroll_end_date.isoformat(),
        ))

        result = cursor.fetchone()

    finally:

        conn.close()

    #
    # First payroll month
    #
    if result is None:

        print(
            "No previous cutoff date found"
        )

        payroll_start_date = (
            payroll_end_date
            - timedelta(days=29)
        )

    else:

        previous_cutoff = (
            datetime.strptime(
                result[0],
                "%Y-%m-%d"
            ).date()
        )

        if previous_cutoff >= payroll_end_date:

            raise ValueError(
                f"Invalid payroll period: "
                f"{previous_cutoff} -> "
                f"{payroll_end_date}"
            )

        payroll_start_date = (
            previous_cutoff
            + timedelta(days=1)
        )

    return (
        payroll_start_date,
        payroll_end_date
    )