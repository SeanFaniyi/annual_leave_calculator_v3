import sqlite3


class Schema:

    def __init__(self, connection: sqlite3.Connection):
        self.connection = connection
        self.cursor = connection.cursor()

    def create_tables(self) -> None:
        """
        Create all tables required by the payroll engine.
        """

        self.cursor.execute(
            "PRAGMA foreign_keys = ON"
        )

        # -------------------------------------------------
        # Payroll Months
        # -------------------------------------------------

        self.cursor.execute("""
            CREATE TABLE IF NOT EXISTS payroll_months (

                id INTEGER PRIMARY KEY,

                cutoff_date TEXT NOT NULL UNIQUE

            )
        """)

        # -------------------------------------------------
        # Payroll Records
        # -------------------------------------------------

        self.cursor.execute("""
            CREATE TABLE IF NOT EXISTS payroll_records (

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
            )
        """)

        self.connection.commit()