from pathlib import Path
import sys

PROJECT_ROOT = (
    Path(__file__).resolve().parent.parent
)

sys.path.insert(
    0,
    str(PROJECT_ROOT)
)

from pathlib import Path
from datetime import date
import sqlite3

from database.schema import Schema

from ingestion import staff_info_formatter
from ingestion import payroll_parser
from ingestion import metric_appender

from database.month_handler import save_month


BASE_DIR = Path(__file__).parent

GENERATED_DIR = (
    BASE_DIR
    / "generated"
)

TEST_DB = (
    BASE_DIR
    / "test_payroll.db"
)

TEST_STAFF_INFO = (
    BASE_DIR
    / "test_staff_info.xlsx"
)


MONTH_LOOKUP = {

    "Apr-2025": date(2025, 4, 25),
    "May-2025": date(2025, 5, 30),
    "Jun-2025": date(2025, 6, 27),
    "Jul-2025": date(2025, 7, 25),
    "Aug-2025": date(2025, 8, 29),
    "Sep-2025": date(2025, 9, 26),
    "Oct-2025": date(2025, 10, 31),
    "Nov-2025": date(2025, 11, 28),
    "Dec-2025": date(2025, 12, 26),
    "Jan-2026": date(2026, 1, 30),
    "Feb-2026": date(2026, 2, 27),
    "Mar-2026": date(2026, 3, 27)

}


def create_fresh_database():

    if TEST_DB.exists():
        TEST_DB.unlink()

    connection = sqlite3.connect(
        TEST_DB
    )

    Schema(
        connection
    ).create_tables()

    connection.close()

    print(
        f"Created database:\n"
        f"{TEST_DB}"
    )


def get_month_pairs():

    pairs = []

    for hour_file in sorted(
        GENERATED_DIR.glob(
            "*_hour.csv" \
            ""
        )
    ):

        pay_file = (
            GENERATED_DIR
            / hour_file.name.replace(
                "_hour.csv",
                "_pay.csv"
            )
        )

        if not pay_file.exists():

            raise FileNotFoundError(
                pay_file
            )

        pairs.append(
            (
                hour_file,
                pay_file
            )
        )



        pairs.sort(
        key=lambda pair: MONTH_LOOKUP[
            pair[0].stem.replace(
                "_hour",
                ""
                )
            ]
        )

    return pairs


def import_month(hour_file, pay_file):
    month_name = (hour_file.stem.replace("_hour",""))
    cutoff_date = (MONTH_LOOKUP[month_name])

    print(f"\nImporting {month_name}")

    records = (
        staff_info_formatter.load_monthly_records(
            hour_file,
            pay_file
        )
    )

    #
    # IMPORTANT
    #
    # Your parser currently loads
    # production staff info.
    #
    # You need to update
    # parse_data()
    # to accept:
    #
    # staff_info_path=
    #
    staff_dict = (
        payroll_parser.parse_data(
            records,
            TEST_STAFF_INFO
        )
    )

    staff_dict = (
        metric_appender.append_metrics(
            staff_dict,
            cutoff_date,
            db_path=TEST_DB
        )
    )

    print(
    f"Employees: "
    f"{len(staff_dict)}"
    )

    for name, employee in staff_dict.items():

        print(
            name,
            len(employee)
        )
        

    save_month(
        staff_dict,
        cutoff_date,
        db_path=TEST_DB
    )

    print(
        f"Saved "
        f"{month_name}"
    )


def print_summary():

    connection = sqlite3.connect(
        TEST_DB
    )

    cursor = connection.cursor()

    cursor.execute("""
        SELECT COUNT(*)
        FROM payroll_months
    """)

    month_count = (cursor.fetchone()[0])

    cursor.execute("""
        SELECT COUNT(*)
        FROM payroll_records
    """)

    record_count = (
        cursor.fetchone()[0]
    )

    connection.close()

    print("\n")
    print("=" * 50)

    print("Months Imported: {month_count}")

    print(f"Records Saved: {record_count}")

    print("=" * 50)


def main():

    create_fresh_database()

    pairs = (get_month_pairs())

    for (hour_file,pay_file) in pairs:
        import_month(hour_file,pay_file)

    print_summary()


if __name__ == "__main__":
    main()