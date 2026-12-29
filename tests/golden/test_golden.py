"""Golden tests for the annual leave calculation engine.

Each test uses a small set of made-up payrolls with answers worked out by
hand. They never read the payroll database or the staff sheet.
"""

import unittest
from calendar import monthrange
from datetime import date
from unittest.mock import patch

from ingestion import calculate_metrics as engine


FY = 2026
FY_END = date(2027, 3, 31)

LAST_YEAR = [(2025, month) for month in range(4, 13)] + [
    (2026, 1), (2026, 2), (2026, 3)
]
THIS_YEAR = [(2026, month) for month in range(4, 13)] + [
    (2027, 1), (2027, 2), (2027, 3)
]

NAME = "Test Employee"


def month_end(year, month):
    return date(year, month, monthrange(year, month)[1])


class GoldenCalculationTests(unittest.TestCase):

    def setUp(self):
        self.employees = []
        self.records = []
        self.special_cases = []
        self.round_each_payroll = True

    def add_employee(self, start, name=NAME, contracted=None, left=None,
                     carry_over=0):
        self.employees.append({
            "name": name,
            "start_date": start.isoformat(),
            "end_date": left.isoformat() if left else None,
            "contracted_weekly_hours": contracted,
            "carry_over_hours": carry_over,
        })

    def add_payrolls(self, months, hours, holiday=0, name=NAME):
        """Add one payroll per month, with the same hours on each."""
        for year, month in months:
            self.records.append({
                "name": name,
                "cutoff_date": month_end(year, month),
                "normal_effective_hours": hours,
                "estimated_holiday_hours": holiday,
            })

    def calculate(self, calculate_to=FY_END):
        with (
            patch.object(
                engine, "load_employee_data", return_value=self.employees
            ),
            patch.object(
                engine,
                "load_payroll_records",
                side_effect=lambda _test, cutoff: [
                    record for record in self.records
                    if record["cutoff_date"] <= cutoff
                ],
            ),
            patch.object(
                engine,
                "load_special_case_periods",
                return_value=self.special_cases,
            ),
            patch.object(
                engine.settings,
                "ROUND_LEAVE_EACH_PAYROLL",
                self.round_each_payroll,
            ),
        ):
            return engine.calculate_employee_ytd_results(FY, calculate_to)

    def result(self, calculate_to=FY_END):
        results, _excluded = self.calculate(calculate_to)
        self.assertEqual(len(results), 1)
        return results[0]

    # ---------------------------------------------------------------
    # Actual leave
    # ---------------------------------------------------------------

    def test_leave_comes_from_this_years_hours(self):
        """Hours double: leave follows this year, not last year."""
        self.add_employee(date(2020, 1, 1))
        self.add_payrolls(LAST_YEAR, 50)
        self.add_payrolls(THIS_YEAR, 100)

        result = self.result()

        # 100h x 12.07% = 12.07h, so 12h a month.
        self.assertEqual(result["leave_accrued_hours"], 144)
        # 50h x 12.07% = 6.035h, so 6h a month.
        self.assertEqual(result["estimate"]["leave_hours"], 72)

    def test_leave_falls_when_hours_fall(self):
        self.add_employee(date(2020, 1, 1))
        self.add_payrolls(LAST_YEAR, 100)
        self.add_payrolls(THIS_YEAR, 50)

        self.assertEqual(self.result()["leave_accrued_hours"], 72)

    def test_leave_only_counts_payrolls_up_to_the_date(self):
        self.add_employee(date(2020, 1, 1))
        self.add_payrolls(THIS_YEAR, 100)

        result = self.result(date(2026, 7, 15))

        # April, May and June only.
        self.assertEqual(result["leave_accrued_hours"], 36)
        self.assertEqual(result["last_payroll_date"], "2026-06-30")

    def test_everyone_uses_the_same_method(self):
        """Contract type and start date do not change how leave accrues."""
        for contracted, start in (
            (None, date(2020, 1, 1)),
            (0, date(2026, 4, 1)),
            (20, date(2025, 10, 1)),
        ):
            with self.subTest(contracted=contracted, start=start):
                self.setUp()
                self.add_employee(start, contracted=contracted)
                self.add_payrolls(THIS_YEAR, 100)
                self.assertEqual(self.result()["leave_accrued_hours"], 144)

    def test_remaining_excludes_carry_over(self):
        self.add_employee(date(2020, 1, 1), carry_over=8)
        self.add_payrolls(THIS_YEAR, 100, holiday=5)

        result = self.result()

        self.assertEqual(result["leave_taken_hours"], 60)
        self.assertEqual(result["accrued_remaining_hours"], 84)
        self.assertEqual(result["carry_over_hours"], 8)

    def test_remaining_can_be_negative(self):
        self.add_employee(date(2020, 1, 1))
        self.add_payrolls([(2026, 4)], 100, holiday=40)

        self.assertEqual(
            self.result(date(2026, 4, 30))["accrued_remaining_hours"], -28
        )

    def test_high_hours_are_not_capped(self):
        self.add_employee(date(2020, 1, 1))
        self.add_payrolls(THIS_YEAR, 260)

        # 260h x 12.07% = 31.382h, so 31h a month.
        self.assertEqual(self.result()["leave_accrued_hours"], 372)

    # ---------------------------------------------------------------
    # Rounding
    # ---------------------------------------------------------------

    def test_rounds_to_nearest_hour_on_each_payroll(self):
        self.add_employee(date(2020, 1, 1))
        self.add_payrolls([(2026, 4)], 70)   # 8.449h rounds down to 8
        self.add_payrolls([(2026, 5)], 130)  # 15.691h rounds up to 16

        self.assertEqual(self.result()["leave_accrued_hours"], 24)

    def test_exactly_half_an_hour_rounds_up(self):
        with patch.object(
            engine.settings, "ROUND_LEAVE_EACH_PAYROLL", True
        ):
            self.assertEqual(
                engine.calculate_accrued_leave([8.5 / 0.1207]), 9
            )

    def test_can_round_once_at_the_end_instead(self):
        self.round_each_payroll = False
        self.add_employee(date(2020, 1, 1))
        self.add_payrolls(THIS_YEAR, 100)

        # 1,200h x 12.07% = 144.84h, rounded up once.
        self.assertEqual(self.result()["leave_accrued_hours"], 145)

    # ---------------------------------------------------------------
    # Estimates
    # ---------------------------------------------------------------

    def test_estimate_uses_full_financial_year(self):
        self.add_employee(date(2025, 4, 1))
        self.add_payrolls(LAST_YEAR, 100, holiday=10)
        self.add_payrolls(THIS_YEAR, 50)

        estimate = self.result()["estimate"]

        self.assertEqual(estimate["basis"], "Full fin year")
        self.assertEqual(estimate["hours_worked"], 1200)
        self.assertEqual(estimate["holiday_taken_hours"], 120)
        self.assertEqual(estimate["leave_hours"], 144)
        self.assertAlmostEqual(estimate["book_ahead_hours"], 115.2)
        # Paid holiday counts: 1,320h over 365 days.
        self.assertAlmostEqual(
            estimate["average_weekly_hours"], 1320 / (365 / 7)
        )

    def test_estimate_uses_past_12_months_without_a_full_year(self):
        """Started one day too late for the full financial year."""
        self.add_employee(date(2025, 4, 2))
        self.add_payrolls(LAST_YEAR, 100)
        self.add_payrolls(THIS_YEAR, 50)

        estimate = self.result(date(2026, 9, 30))["estimate"]

        # October to March at 100h, then April to September at 50h.
        self.assertEqual(estimate["basis"], "Past 12 months")
        self.assertEqual(estimate["hours_worked"], 900)
        self.assertEqual(estimate["leave_hours"], 6 * 12 + 6 * 6)

    def test_estimate_starts_on_one_year_anniversary(self):
        self.add_employee(date(2025, 8, 20))
        self.add_payrolls(LAST_YEAR[4:], 100)
        self.add_payrolls(THIS_YEAR, 100)

        self.assertIsNone(self.result(date(2026, 8, 19))["estimate"])
        self.assertIsNotNone(self.result(date(2026, 8, 20))["estimate"])

    def test_no_estimate_without_12_payrolls_loaded(self):
        """Missing history must not look like a year of low hours."""
        self.add_employee(date(2020, 1, 1))
        self.add_payrolls(LAST_YEAR[6:], 100)

        self.assertIsNone(self.result(date(2026, 4, 10))["estimate"])

    def test_month_without_work_counts_as_zero_hours(self):
        """Other staff were paid that month, so the payroll is not missing."""
        self.add_employee(date(2020, 1, 1))
        self.add_payrolls(LAST_YEAR[1:], 100)
        self.add_payrolls(LAST_YEAR, 80, name="Colleague")

        estimate = self.result()["estimate"]

        self.assertEqual(estimate["basis"], "Full fin year")
        self.assertEqual(estimate["leave_hours"], 132)

    # ---------------------------------------------------------------
    # Average weekly hours
    # ---------------------------------------------------------------

    def test_average_only_covers_loaded_payrolls(self):
        """Days after the last payroll must not drag the average down."""
        self.add_employee(date(2020, 1, 1))
        self.add_payrolls(LAST_YEAR, 100)
        self.add_payrolls(THIS_YEAR[:3], 100, holiday=30)

        self.assertAlmostEqual(
            self.result(date(2026, 7, 28))["average_weekly_hours"],
            390 / (91 / 7),
        )

    def test_average_counts_from_start_date(self):
        self.add_employee(date(2026, 6, 17))
        self.add_payrolls([(2026, 4), (2026, 5)], 80, name="Colleague")
        self.add_payrolls([(2026, 6)], 40)

        # 17 to 30 June is exactly two weeks.
        self.assertAlmostEqual(
            self.result(date(2026, 6, 30))["average_weekly_hours"], 20
        )

    # ---------------------------------------------------------------
    # Contracted minimum
    # ---------------------------------------------------------------

    def test_contracted_minimum_full_year(self):
        self.add_employee(date(2020, 1, 1), contracted=30)

        # The full-year figure, even part way through the year.
        self.assertAlmostEqual(
            self.result(date(2026, 6, 30))["contracted_minimum_leave_hours"],
            168,
        )

    def test_contracted_minimum_reduced_for_leaver(self):
        self.add_employee(
            date(2020, 1, 1), contracted=30, left=date(2026, 9, 30)
        )

        # 1 April to 30 September is 183 days.
        self.assertAlmostEqual(
            self.result()["contracted_minimum_leave_hours"], 168 * 183 / 365
        )

    def test_contracted_minimum_reduced_for_starter(self):
        self.add_employee(date(2026, 10, 1), contracted=30)

        # 1 October to 31 March is 182 days.
        self.assertAlmostEqual(
            self.result()["contracted_minimum_leave_hours"], 168 * 182 / 365
        )

    def test_no_contracted_minimum_for_irregular_hours(self):
        for contracted in (None, 0):
            with self.subTest(contracted=contracted):
                self.setUp()
                self.add_employee(date(2020, 1, 1), contracted=contracted)
                self.assertIsNone(
                    self.result()["contracted_minimum_leave_hours"]
                )

    # ---------------------------------------------------------------
    # Leavers, starters and special cases
    # ---------------------------------------------------------------

    def test_leaver_keeps_what_they_accrued(self):
        self.add_employee(date(2020, 1, 1), left=date(2026, 9, 30))
        self.add_payrolls(THIS_YEAR[:6], 100, holiday=5)

        result = self.result()

        self.assertTrue(result["has_left"])
        self.assertEqual(result["date_left"], "2026-09-30")
        self.assertEqual(result["leave_accrued_hours"], 72)
        self.assertEqual(result["accrued_remaining_hours"], 42)

    def test_future_leave_date_is_still_active(self):
        self.add_employee(date(2020, 1, 1), left=date(2027, 1, 15))

        result = self.result(date(2026, 10, 31))

        self.assertFalse(result["has_left"])
        self.assertIsNone(result["date_left"])

    def test_people_who_left_before_this_year_are_not_listed(self):
        self.add_employee(date(2020, 1, 1), left=date(2025, 12, 31))
        self.add_payrolls(LAST_YEAR[:9], 100)

        self.assertEqual(self.calculate(), ([], []))

    def test_final_pay_after_leaving_last_year_is_still_listed(self):
        self.add_employee(date(2020, 1, 1), left=date(2026, 3, 28))
        self.add_payrolls([(2026, 4)], 0, holiday=20)

        self.assertEqual(self.result()["leave_taken_hours"], 20)

    def test_people_who_have_not_started_are_not_listed(self):
        self.add_employee(date(2026, 12, 1))

        self.assertEqual(self.calculate(date(2026, 11, 30)), ([], []))

    def test_special_case_this_year_is_excluded(self):
        self.add_employee(date(2020, 1, 1))
        self.special_cases = [{
            "name": NAME,
            "start_date": date(2026, 7, 1),
            "end_date": date.max,
            "reason": "Maternity",
        }]

        results, excluded = self.calculate()

        self.assertEqual(results, [])
        self.assertEqual(excluded, [{
            "name": NAME,
            "reason": "Maternity",
            "start_date": "2026-07-01",
            "end_date": None,
        }])

    def test_special_case_from_last_year_is_included(self):
        self.add_employee(date(2020, 1, 1))
        self.special_cases = [{
            "name": NAME,
            "start_date": date(2025, 7, 1),
            "end_date": date(2026, 3, 31),
            "reason": "Sickness",
        }]

        results, excluded = self.calculate()

        self.assertEqual(len(results), 1)
        self.assertEqual(excluded, [])


if __name__ == "__main__":
    unittest.main()
