import sqlite3
from pathlib import Path

from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill, Alignment

from config import settings
from database.schema import Schema
from ui.signals import log_msg_bus as signal
from datetime import date



BASE_DIR = Path(__file__).resolve().parent.parent
TEST_DATABASE_PATH = BASE_DIR / "tests" / "test.db"
REAL_DATABASE_PATH = BASE_DIR / "database" / "payroll.db"


def get_database_path():
    """Return the database selected by DEBUG_MODE."""
    if settings.DEBUG_MODE:
        return TEST_DATABASE_PATH

    return REAL_DATABASE_PATH


def get_connection(db_path=None):
    """Create a database connection with foreign keys enabled."""
    if db_path is None:
        db_path = get_database_path()

    db_path = Path(db_path)
    db_path.parent.mkdir(parents=True, exist_ok=True)

    connection = sqlite3.connect(db_path)
    connection.row_factory = sqlite3.Row
    connection.execute("PRAGMA foreign_keys = ON")

    # A new computer starts with no database, so create the tables.
    Schema(connection).create_tables()

    return connection


def save_month(staff_dict, cutoff_date, db_path=None):
    """
    Save a complete payroll month.

    employee[0] = config
    employee[1] = payroll
    employee[2] = metrics
    """

    conn = get_connection(db_path)

    try:
        cursor = conn.cursor()

        cursor.execute("""
            SELECT id
            FROM payroll_months
            WHERE cutoff_date = ?
        """, (cutoff_date.isoformat(),))

        if cursor.fetchone():
            raise ValueError(
                f"Payroll month already exists: {cutoff_date}"
            )

        cursor.execute("""
            INSERT INTO payroll_months (cutoff_date)
            VALUES (?)
        """, (cutoff_date.isoformat(),))

        payroll_month_id = cursor.lastrowid

        for name, employee in staff_dict.items():

            if len(employee) < 3:
                continue

            payroll = employee[1]
            metrics = employee[2]

            cursor.execute("""
                INSERT INTO payroll_records (
                    payroll_month_id,
                    employee_name,
                    total_payments,
                    holiday_pay,
                    normal_pay,
                    expected_rate,
                    effective_hours
                )
                VALUES (?, ?, ?, ?, ?, ?, ?)
            """, (
                payroll_month_id,
                name,
                float(payroll.get("Total Payments", 0)),
                float(metrics.get("holiday_pay", 0)),
                float(metrics.get("normal_pay", 0)),
                float(metrics.get("expected_rate", 0)),
                float(metrics.get("effective_hours", 0))
            ))

        conn.commit()
        signal.success("Entry Successful")

    except Exception as error:
        conn.rollback()
        signal.critical(f"Entry failed: {error}")
        raise

    finally:
        conn.close()


def get_all_months(db_path=None):
    """Return all payroll months, newest first, with record counts."""

    conn = get_connection(db_path)

    try:
        rows = conn.execute("""
            SELECT
                pm.id,
                pm.cutoff_date,
                COUNT(pr.id) AS employee_count
            FROM payroll_months pm
            LEFT JOIN payroll_records pr
                ON pr.payroll_month_id = pm.id
            GROUP BY pm.id, pm.cutoff_date
            ORDER BY pm.cutoff_date DESC
        """).fetchall()

        return [dict(row) for row in rows]

    finally:
        conn.close()


def get_month_records(month_id, db_path=None):
    """Return all employee records belonging to one payroll month."""

    conn = get_connection(db_path)

    try:
        rows = conn.execute("""
            SELECT
                id,
                employee_name,
                total_payments,
                holiday_pay,
                normal_pay,
                expected_rate,
                effective_hours
            FROM payroll_records
            WHERE payroll_month_id = ?
            ORDER BY employee_name COLLATE NOCASE
        """, (month_id,)).fetchall()

        return [dict(row) for row in rows]

    finally:
        conn.close()


def delete_month(month_id, db_path=None):
    """
    Delete an entire payroll month and its associated records.

    Foreign-key cascading is enabled on this connection.
    """

    conn = get_connection(db_path)

    try:
        cursor = conn.cursor()

        cursor.execute("BEGIN")

        cursor.execute("""
            SELECT cutoff_date
            FROM payroll_months
            WHERE id = ?
        """, (month_id,))

        month = cursor.fetchone()

        if month is None:
            raise ValueError("The selected payroll month no longer exists.")

        cutoff_date = month["cutoff_date"]

        cursor.execute("""
            DELETE FROM payroll_months
            WHERE id = ?
        """, (month_id,))

        if cursor.rowcount != 1:
            raise RuntimeError("The payroll month could not be deleted.")

        conn.commit()

        return cutoff_date

    except Exception:
        conn.rollback()
        raise

    finally:
        conn.close()


def dump_database_by_month(output_path, db_path=None):
    """
    Export the complete selected database to an XLSX workbook.

    Each UK financial year (1 April to 31 March) gets one worksheet.
    Payroll records are ordered chronologically by cutoff date, then employee.
    """

    output_path = Path(output_path)
    output_path.parent.mkdir(parents=True, exist_ok=True)

    conn = get_connection(db_path)

    try:
        months = conn.execute("""
            SELECT id, cutoff_date
            FROM payroll_months
            ORDER BY cutoff_date ASC
        """).fetchall()

        workbook = Workbook()
        workbook.remove(workbook.active)

        headers = [
            "Payroll Cutoff",
            "Employee",
            "Total Payments",
            "Holiday Pay",
            "Normal Pay",
            "Expected Rate",
            "Effective Hours",
        ]

        financial_years = {}

        for month in months:
            cutoff_date = date.fromisoformat(month["cutoff_date"])

            # UK financial year runs from 1 April to 31 March.
            financial_year_start = (
                cutoff_date.year
                if cutoff_date.month >= 4
                else cutoff_date.year - 1
            )
            financial_year_end = financial_year_start + 1
            financial_year_name = (
                f"FY {financial_year_start}-{str(financial_year_end)[-2:]}"
            )

            financial_years.setdefault(financial_year_name, []).append(
                (month, cutoff_date)
            )

        total_records = 0
        
        for financial_year_name, year_months in financial_years.items():
            worksheet = workbook.create_sheet(title=financial_year_name)
            worksheet.append(headers)

            # Ensure rows are chronological within the financial year.
            year_months.sort(key=lambda item: item[1])

            for month, cutoff_date in year_months:
                records = conn.execute("""
                    SELECT
                        employee_name,
                        total_payments,
                        holiday_pay,
                        normal_pay,
                        expected_rate,
                        effective_hours
                    FROM payroll_records
                    WHERE payroll_month_id = ?
                    ORDER BY employee_name COLLATE NOCASE
                """, (month["id"],)).fetchall()

                for record in records:
                    worksheet.append([
                        cutoff_date.isoformat(),
                        record["employee_name"],
                        record["total_payments"],
                        record["holiday_pay"],
                        record["normal_pay"],
                        record["expected_rate"],
                        record["effective_hours"],
                    ])

                total_records += len(records)

            for cell in worksheet[1]:
                cell.font = Font(bold=True, color="FFFFFF")
                cell.fill = PatternFill(
                    fill_type="solid",
                    fgColor="6328C7"
                )
                cell.alignment = Alignment(horizontal="center")

            worksheet.freeze_panes = "A2"
            worksheet.auto_filter.ref = worksheet.dimensions

            for column_cells in worksheet.columns:
                max_length = max(
                    len(str(cell.value or ""))
                    for cell in column_cells
                )
                worksheet.column_dimensions[
                    column_cells[0].column_letter
                ].width = min(max(max_length + 2, 12), 32)

        # An empty database still produces a useful, valid workbook.
        if not months:
            worksheet = workbook.create_sheet(title="No Data")
            worksheet.append(["The database contains no payroll months."])

        workbook.save(output_path)

        return {
            "path": str(output_path),
            "financial_year_count": len(financial_years),
            "month_count": len(months),
            "record_count": total_records,
        }

    finally:
        conn.close()
