
import unittest
import sqlite3
import tempfile
import pandas

from datetime import date
from pathlib import Path

from database.backup import backup_database
from database.month_handler import delete_month, get_all_months, save_month
from ingestion.import_checks import (
    parse_report_month,
    warn_about_existing_month,
    warn_about_wrong_month,
)
from ingestion.metric_appender import (
    append_metrics,
    determine_payroll_period,
    calculate_expected_rate,
    verify_float,
)
from ingestion.payroll_parser import parse_data
from ingestion.staff_info_formatter import (
    read_payroll_file,
    warn_about_unmatched_names,
)
from ui.signals import log_msg_bus


class TestMetricAppender(unittest.TestCase):

    # ---------------------------------------------------------
    # Shared test helpers
    # ---------------------------------------------------------

    def create_database(self, database_path):
        """Create the payroll_months table used by the tests."""

        connection = sqlite3.connect(database_path)

        connection.execute("""
            CREATE TABLE payroll_months (
                cutoff_date TEXT
            )
        """)

        connection.commit()
        connection.close()

    def create_employee_config(
        self,
        join_date="2024-01-01",
        leave_date=None,
        r1_date="2024-01-01",
        r1_rate=10,
        r2_date=None,
        r2_rate=None,
        r3_date=None,
        r3_rate=None
    ):
        """Create a configuration record with up to three hourly rates."""

        return {
            "Join Date": join_date,
            "Leave Date": leave_date,
            "R1 Date": r1_date,
            "R1 Rate": r1_rate,
            "R2 Date": r2_date,
            "R2 Rate": r2_rate,
            "R3 Date": r3_date,
            "R3 Rate": r3_rate,
        }

    # ---------------------------------------------------------
    # 1. determine_payroll_period()
    # ---------------------------------------------------------

    def test_first_payroll_import_uses_30_day_period(self):
        """Without a previous import, the period should cover 30 days."""

        with tempfile.TemporaryDirectory() as temp_dir:
            database_path = Path(temp_dir) / "test.db"
            self.create_database(database_path)

            period_start, period_end = determine_payroll_period(
                date(2024, 1, 31),
                str(database_path)
            )

        self.assertEqual(period_start, date(2024, 1, 2))
        self.assertEqual(period_end, date(2024, 1, 31))

    def test_next_payroll_period_starts_after_previous_cutoff(self):
        """A new period should start the day after the last cutoff."""

        with tempfile.TemporaryDirectory() as temp_dir:
            database_path = Path(temp_dir) / "test.db"
            self.create_database(database_path)

            connection = sqlite3.connect(database_path)
            connection.execute(
                "INSERT INTO payroll_months (cutoff_date) VALUES (?)",
                ("2024-01-31",)
            )
            connection.commit()
            connection.close()

            period_start, period_end = determine_payroll_period(
                date(2024, 2, 29),
                str(database_path)
            )

        self.assertEqual(period_start, date(2024, 2, 1))
        self.assertEqual(period_end, date(2024, 2, 29))

    def test_historical_import_ignores_later_cutoffs(self):
        """A later stored month must not be used for an earlier import."""

        with tempfile.TemporaryDirectory() as temp_dir:
            database_path = Path(temp_dir) / "test.db"
            self.create_database(database_path)

            connection = sqlite3.connect(database_path)
            connection.executemany(
                "INSERT INTO payroll_months (cutoff_date) VALUES (?)",
                [
                    ("2026-04-02",),
                    ("2026-05-02",),
                    ("2026-06-02",),
                ]
            )
            connection.commit()
            connection.close()

            # Import May even though June is already in the database.
            period_start, period_end = determine_payroll_period(
                date(2026, 5, 2),
                str(database_path)
            )

        self.assertEqual(period_start, date(2026, 4, 3))
        self.assertEqual(period_end, date(2026, 5, 2))

    def test_import_with_no_earlier_cutoff_uses_30_day_period(self):
        """Future cutoffs must not prevent first-period fallback."""

        with tempfile.TemporaryDirectory() as temp_dir:
            database_path = Path(temp_dir) / "test.db"
            self.create_database(database_path)

            connection = sqlite3.connect(database_path)
            connection.execute(
                "INSERT INTO payroll_months (cutoff_date) VALUES (?)",
                ("2026-06-02",)
            )
            connection.commit()
            connection.close()

            period_start, period_end = determine_payroll_period(
                date(2026, 5, 2),
                str(database_path)
            )

        self.assertEqual(period_start, date(2026, 4, 3))
        self.assertEqual(period_end, date(2026, 5, 2))

    # ---------------------------------------------------------
    # 2. calculate_expected_rate()
    # ---------------------------------------------------------

    def test_single_rate_returns_that_rate(self):
        """An employee with one valid rate should use that rate."""

        config = self.create_employee_config(r1_rate=12)

        result = calculate_expected_rate(
            config,
            date(2024, 1, 1),
            date(2024, 1, 31)
        )

        self.assertEqual(result, 12)

    def test_promotion_during_period_returns_weighted_average(self):
        """A rate change halfway through the period should be weighted."""

        config = self.create_employee_config(
            r1_date="2024-01-01",
            r1_rate=10,
            r2_date="2024-01-06",
            r2_rate=20
        )

        result = calculate_expected_rate(
            config,
            date(2024, 1, 1),
            date(2024, 1, 10)
        )

        # Five days at £10 and five days at £20.
        self.assertEqual(result, 15)

    def test_employee_joining_after_period_returns_zero(self):
        """An employee who has not joined yet should have no expected rate."""

        config = self.create_employee_config(
            join_date="2024-02-01"
        )

        result = calculate_expected_rate(
            config,
            date(2024, 1, 1),
            date(2024, 1, 31)
        )

        self.assertEqual(result, 0)

    def test_missing_rates_returns_zero(self):
        """Without any valid rate entries, the expected rate is zero."""

        config = self.create_employee_config(
            r1_date=None,
            r1_rate=None,
            r2_date=None,
            r2_rate=None,
            r3_date=None,
            r3_rate=None
        )

        result = calculate_expected_rate(
            config,
            date(2024, 1, 1),
            date(2024, 1, 31)
        )

        self.assertEqual(result, 0)

    def test_leave_date_is_included_in_employment_period(self):
        """The employee's final employed day is included in the rate average."""

        config = self.create_employee_config(
            leave_date="2024-01-05",
            r1_date="2024-01-01",
            r1_rate=10,
            r2_date="2024-01-06",
            r2_rate=20
        )

        result = calculate_expected_rate(
            config,
            date(2024, 1, 1),
            date(2024, 1, 10)
        )

        # The employee leaves on 5 January, before the £20 rate begins.
        self.assertEqual(result, 10)

    def test_employee_leaving_before_period_returns_zero(self):
        """An employee who left before the period has no expected rate."""

        config = self.create_employee_config(
            leave_date="2023-12-31"
        )

        result = calculate_expected_rate(
            config,
            date(2024, 1, 1),
            date(2024, 1, 31)
        )

        self.assertEqual(result, 0)

    def test_future_leave_date_does_not_reduce_current_period(self):
        """A future leaving date does not shorten an earlier payroll period."""

        config = self.create_employee_config(
            leave_date="2024-02-15",
            r1_date="2024-01-01",
            r1_rate=10,
            r2_date="2024-01-06",
            r2_rate=20
        )

        result = calculate_expected_rate(
            config,
            date(2024, 1, 1),
            date(2024, 1, 10)
        )

        self.assertEqual(result, 15)

    def test_employee_joining_partway_through_period(self):
        """Only days from the employee's join date should be counted."""

        config = self.create_employee_config(
            join_date="2024-01-06",
            r1_date="2024-01-01",
            r1_rate=20
        )

        result = calculate_expected_rate(
            config,
            date(2024, 1, 1),
            date(2024, 1, 10)
        )

        self.assertEqual(result, 20)

    # ---------------------------------------------------------
    # 3. verify_float()
    # ---------------------------------------------------------

    def test_valid_number_is_converted_to_float(self):
        """A numeric string should become a float."""

        self.assertEqual(verify_float("14.50"), 14.5)

    def test_integer_is_converted_to_float(self):
        """An integer should also become a float."""

        result = verify_float(15)

        self.assertEqual(result, 15.0)
        self.assertIsInstance(result, float)

    def test_blank_string_returns_zero(self):
        """A blank string should be treated as zero."""

        self.assertEqual(verify_float(""), 0)

    def test_whitespace_string_returns_zero(self):
        """A string containing only spaces should be treated as zero."""

        self.assertEqual(verify_float("   "), 0)

    def test_missing_value_returns_zero(self):
        """A missing value should be treated as zero."""

        self.assertEqual(verify_float(None), 0)

    def test_nan_returns_zero(self):
        """A NaN value should be treated as zero."""

        self.assertEqual(verify_float(float("nan")), 0)

    def test_non_numeric_string_raises_error(self):
        """An unrecognisable value should not silently become zero."""

        with self.assertRaises(ValueError):
            verify_float("not a number")

    # ---------------------------------------------------------
    # 4. append_metrics()
    # ---------------------------------------------------------

    def test_employee_receives_correct_calculated_metrics(self):
        """Valid employee data should receive a metrics record."""

        with tempfile.TemporaryDirectory() as temp_dir:
            database_path = Path(temp_dir) / "test.db"
            self.create_database(database_path)

            employees = {
                "John Smith": [
                    self.create_employee_config(),
                    {
                        "Total Payments": 1100,
                        "Holiday (R1) Pay": 100
                    }
                ]
            }

            result = append_metrics(
                employees,
                date(2024, 1, 31),
                str(database_path)
            )

        metrics = result["John Smith"][2]

        self.assertEqual(metrics["expected_rate"], 10)
        self.assertEqual(metrics["holiday_pay"], 100)
        self.assertEqual(metrics["normal_pay"], 1000)
        self.assertEqual(metrics["effective_hours"], 100)

    def test_employee_without_payroll_data_is_skipped(self):
        """An employee without both input records should not be processed."""

        with tempfile.TemporaryDirectory() as temp_dir:
            database_path = Path(temp_dir) / "test.db"
            self.create_database(database_path)

            employees = {
                "John Smith": [
                    self.create_employee_config()
                ]
            }

            result = append_metrics(
                employees,
                date(2024, 1, 31),
                str(database_path)
            )

        self.assertEqual(len(result["John Smith"]), 1)

    def test_zero_expected_rate_does_not_cause_division_error(self):
        """If the expected rate is zero, effective hours should be zero."""

        with tempfile.TemporaryDirectory() as temp_dir:
            database_path = Path(temp_dir) / "test.db"
            self.create_database(database_path)

            employees = {
                "John Smith": [
                    self.create_employee_config(
                        r1_date=None,
                        r1_rate=None,
                        r2_date=None,
                        r2_rate=None,
                        r3_date=None,
                        r3_rate=None
                    ),
                    {
                        "Total Payments": 1000,
                        "Holiday (R1) Pay": 0
                    }
                ]
            }

            result = append_metrics(
                employees,
                date(2024, 1, 31),
                str(database_path)
            )

        metrics = result["John Smith"][2]

        self.assertEqual(metrics["expected_rate"], 0)
        self.assertEqual(metrics["effective_hours"], 0)


class TestImportWarnings(unittest.TestCase):
    """Problems that would save wrong hours must be reported."""

    CONFIG = {
        "Join Date": "2020-01-01", "Leave Date": None,
        "R1 Date": "2024-04-01", "R1 Rate": 10,
        "R2 Date": None, "R2 Rate": None,
        "R3 Date": None, "R3 Rate": None,
    }

    def setUp(self):
        self.messages = []
        log_msg_bus.log_requested.connect(self.collect)

    def tearDown(self):
        log_msg_bus.log_requested.disconnect(self.collect)

    def collect(self, _colour, message):
        self.messages.append(message)

    def run_metrics(self, end_date, pay=1000):
        with tempfile.TemporaryDirectory() as temp_dir:
            path = Path(temp_dir) / "test.db"
            connection = sqlite3.connect(path)
            connection.execute(
                "CREATE TABLE payroll_months (cutoff_date TEXT)"
            )
            connection.commit()
            connection.close()
            append_metrics(
                {"Jo": [dict(self.CONFIG), {"Total Payments": pay}]},
                end_date,
                str(path),
            )
        return " ".join(self.messages)

    def test_pay_without_rate_warns(self):
        self.assertIn("no pay rate", self.run_metrics(date(2024, 3, 31)))

    def test_rate_starting_mid_period_warns(self):
        self.assertIn("too high", self.run_metrics(date(2024, 4, 15)))

    def test_valid_rate_or_zero_pay_does_not_warn(self):
        self.assertEqual(self.run_metrics(date(2024, 4, 30)), "")
        self.assertEqual(self.run_metrics(date(2024, 3, 31), pay=0), "")

    def test_unmatched_and_duplicate_names_warn(self):
        hourly = pandas.DataFrame({"Employee": ["Al ", "Bo", "Bo"]})
        pay = pandas.DataFrame({
            "Employee": ["Al", "Bo", "Bo", "Cy", "Total"],
            "Total Payments": [1, 2, 3, 900, 906],
        })
        warn_about_unmatched_names(hourly, pay)
        self.assertEqual(len(self.messages), 2)
        self.assertIn("Cy: paid £900", self.messages[0])
        self.assertIn("Bo: appears more than once", self.messages[1])

    def test_every_employee_is_read_whatever_the_footer_length(self):
        people = ["Al,10", "Bo,20", "Total Smith,25", "Cy,30"]
        head = ["Co", "Summary", "Apr-26,", "Layout", " ,", "  Employee,Pay"]

        with tempfile.TemporaryDirectory() as temp_dir:
            for footer_rows in (0, 5, 31, 60):
                lines = head + people + ["Total,85"] + [" ,x"] * footer_rows
                csv_path = Path(temp_dir) / "report.csv"
                csv_path.write_text("\n".join(lines), encoding="cp1252")

                xlsx_path = Path(temp_dir) / "report.xlsx"
                pandas.DataFrame(
                    [line.split(",") for line in lines]
                ).to_excel(xlsx_path, index=False, header=False)

                for path in (csv_path, xlsx_path):
                    names = read_payroll_file(path).iloc[:, 0].tolist()
                    self.assertEqual(
                        names, ["Al", "Bo", "Total Smith", "Cy"]
                    )

    def test_file_without_total_row_is_rejected(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            path = Path(temp_dir) / "report.csv"
            path.write_text("a\nb\nc\nd\ne\nEmployee,Pay\nAl,10\n")
            with self.assertRaisesRegex(ValueError, "No 'Total' row"):
                read_payroll_file(path)

    def test_report_month_formats(self):
        for text in ("Apr-26", "2026-04-01 00:00:00", "April 2026"):
            self.assertEqual(parse_report_month(text), (2026, 4))
        self.assertIsNone(parse_report_month("nonsense"))

    def test_wrong_month_warns(self):
        warn_about_wrong_month("Apr-26", "Apr-26", date(2026, 4, 25))
        self.assertEqual(self.messages, [])

        warn_about_wrong_month("Apr-26", "May-26", date(2026, 4, 25))
        self.assertEqual(len(self.messages), 1)
        self.assertIn("Main file is for May 2026", self.messages[0])

    def test_existing_month_warns_and_backup_keeps_it(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            path = Path(temp_dir) / "test.db"
            self.assertIsNone(backup_database("before_save", path))

            save_month({}, date(2026, 4, 25), path)
            self.messages.clear()

            warn_about_existing_month(date(2026, 5, 25), path)
            self.assertEqual(self.messages, [])

            warn_about_existing_month(date(2026, 4, 28), path)
            self.assertIn("DUPLICATE MONTH", self.messages[0])

            backup = backup_database("before_delete", path)
            delete_month(1, path)
            self.assertEqual(get_all_months(path), [])
            self.assertEqual(len(get_all_months(backup)), 1)

    def test_duplicate_staff_sheet_name_is_rejected(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            path = Path(temp_dir) / "staff.xlsx"
            pandas.DataFrame({"Employee": ["Al", "Al"]}).to_excel(
                path, index=False
            )
            with self.assertRaisesRegex(ValueError, "more than once"):
                parse_data((pandas.DataFrame(), None), path)


if __name__ == "__main__":
    unittest.main()
