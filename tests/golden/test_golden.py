
"""Golden tests for the annual leave calculation engine.

These tests use small, manually defined employee and payroll records.
They do not use the live payroll database or modify production data.
"""

import unittest
from datetime import date
from unittest.mock import patch

from ingestion import calculate_metrics as engine

import expected_results as expected
import scenarios


class GoldenCalculationTests(unittest.TestCase):

    def setUp(self):
        self.employees = []
        self.records = []
        self.special_cases = []

    def payroll_record(self, name, financial_year_start_year, hours, holiday_hours=0):
        """Create a payroll record in the format expected by the engine."""
        return {
            "name": name,
            "financial_year_start_year": financial_year_start_year,
            "normal_effective_hours": hours,
            "estimated_holiday_hours": holiday_hours,
        }

    def calculate(self):
        """Run the real calculation function with controlled test inputs."""
        with (
            patch.object(
                engine,
                "load_employee_data",
                return_value=self.employees,
            ),
            patch.object(
                engine,
                "load_payroll_records",
                return_value=self.records,
            ),
            patch.object(
                engine,
                "load_special_case_periods",
                return_value=self.special_cases,
            ),
            patch.object(engine.settings, "DEBUG_MODE", True),
        ):
            return engine.calculate_employee_ytd_results(
                financial_year_start_year=scenarios.CURRENT_FY_START_YEAR,
                payroll_cutoff_date=scenarios.CURRENT_FY_END,
            )

    def find_result(self, results, name):
        matches = [
            item for item in results
            if item["name"] == name
        ]

        self.assertEqual(
            len(matches),
            1,
            f"Expected exactly one result for {name}",
        )

        return matches[0]

    def test_standard_full_year_employee(self):
        """A 20-hour employee with a full reference year receives 112 hours."""
        name = "Standard employee"

        self.employees = [
            scenarios.employee(name, date(2024, 4, 1), 20)
        ]

        hours = 20 * 365 / 7

        self.records = [
            self.payroll_record(name, 2025, hours),
            self.payroll_record(name, 2026, hours),
        ]

        results, excluded = self.calculate()
        result = self.find_result(results, name)

        self.assertEqual(excluded, [])

        self.assertAlmostEqual(
            result["contractual_yearly_entitlement_hours"],
            expected.STANDARD_FULL_YEAR_ENTITLEMENT,
        )

        self.assertAlmostEqual(
            result["tracker_entitlement_hours"],
            112.0,
        )

        self.assertAlmostEqual(
            result["remaining_holiday_hours"],
            112.0,
        )

        self.assertFalse(result["accrual_based"])

    def test_zero_hours_employee_without_full_reference_year_uses_accrual(self):
        """A recent zero-hours starter accrues 12.07% of current-year hours."""
        name = "Recent zero-hours employee"

        self.employees = [
            scenarios.employee(name, date(2026, 4, 1), 0)
        ]

        hours = 20 * 365 / 7

        self.records = [
            self.payroll_record(name, 2026, hours)
        ]

        results, excluded = self.calculate()
        result = self.find_result(results, name)

        self.assertEqual(excluded, [])
        self.assertTrue(result["accrual_based"])

        self.assertAlmostEqual(
            result["current_fy_accrued_holiday"],
            expected.ZERO_HOURS_ACCRUAL,
        )

        self.assertAlmostEqual(
            result["tracker_entitlement_hours"],
            expected.ZERO_HOURS_ACCRUAL,
        )

    def test_zero_hours_employee_with_full_reference_year_uses_snapshot(self):
        """An established zero-hours employee uses their reference-year snapshot."""
        name = "Established zero-hours employee"

        self.employees = [
            scenarios.employee(name, date(2025, 4, 1), 0)
        ]

        hours = 20 * 365 / 7

        self.records = [
            self.payroll_record(name, 2025, hours),
            self.payroll_record(name, 2026, hours),
        ]

        results, excluded = self.calculate()
        result = self.find_result(results, name)

        self.assertEqual(excluded, [])

        self.assertFalse(result["accrual_based"])

        self.assertAlmostEqual(
            result["effective_average_weekly_hours"],
            20.0,
        )

        self.assertAlmostEqual(
            result["tracker_entitlement_hours"],
            112.0,
        )

    def test_contract_change_during_current_year_does_not_change_current_snapshot(self):
        """Current-year entitlement remains based on the previous FY snapshot."""
        name = "Contract change employee"

        # The employee's contracted hours have increased to 30.
        self.employees = [
            scenarios.employee(name, date(2024, 4, 1), 30)
        ]

        reference_hours = 20 * 365 / 7
        current_hours = 30 * 365 / 7

        self.records = [
            self.payroll_record(name, 2025, reference_hours),
            self.payroll_record(name, 2026, current_hours),
        ]

        results, excluded = self.calculate()
        result = self.find_result(results, name)

        self.assertEqual(excluded, [])

        self.assertAlmostEqual(
            result["effective_average_weekly_hours"],
            20.0,
        )

        # The previous-year snapshot is 20 hours per week.
        # The current contract must not override this year's snapshot.
        self.assertAlmostEqual(
            result["contractual_yearly_entitlement_hours"],
            expected.STANDARD_FULL_YEAR_ENTITLEMENT,
        )

        self.assertAlmostEqual(
            result["tracker_entitlement_hours"],
            112.0,
        )

    def test_special_case_employee_is_completely_excluded(self):
        """A flagged employee has no calculated result and appears in the log."""
        name = "Manual calculation employee"

        self.employees = [
            scenarios.employee(name, date(2024, 4, 1), 20)
        ]

        hours = 20 * 365 / 7

        self.records = [
            self.payroll_record(name, 2025, hours),
            self.payroll_record(name, 2026, hours),
        ]

        self.special_cases = [{
            "name": name,
            "start_date": date(2026, 7, 1),
            "end_date": date(2026, 7, 31),
            "reason": "Requires manual legal calculation",
        }]

        results, excluded = self.calculate()

        self.assertNotIn(
            name,
            [item["name"] for item in results],
        )

        self.assertEqual(len(excluded), 1)
        self.assertEqual(excluded[0]["name"], name)

        self.assertEqual(
            excluded[0]["reason"],
            "Requires manual legal calculation",
        )

    def test_hours_above_48_are_not_capped(self):
        """The agreed policy uses actual hours without a 48-hour cap."""
        name = "High-hours employee"

        # 60 hours per week, deliberately above the former 48-hour cap.
        self.employees = [
            scenarios.employee(name, date(2024, 4, 1), 60)
        ]

        hours = 60 * 365 / 7

        self.records = [
            self.payroll_record(name, 2025, hours),
            self.payroll_record(name, 2026, hours),
        ]

        results, excluded = self.calculate()
        result = self.find_result(results, name)

        self.assertEqual(excluded, [])

        self.assertAlmostEqual(
            result["effective_average_weekly_hours"],
            60.0,
        )

        self.assertAlmostEqual(
            result["contractual_yearly_entitlement_hours"],
            60 * 5.6,
        )


    def test_mid_year_starter_uses_accrual(self):
        """A starter after the reference FY began uses current-year accrual."""
        name = "Mid-year starter"

        self.employees = [
            scenarios.employee(name, date(2025, 10, 1), 20)
        ]

        current_year_hours = 20 * 365 / 7

        self.records = [
            self.payroll_record(name, 2025, 20 * 182 / 7),
            self.payroll_record(name, 2026, current_year_hours),
        ]

        results, excluded = self.calculate()
        result = self.find_result(results, name)

        self.assertEqual(excluded, [])
        self.assertTrue(result["accrual_based"])

        self.assertAlmostEqual(
            result["current_fy_accrued_holiday"],
            expected.ZERO_HOURS_ACCRUAL,
        )

        self.assertAlmostEqual(
            result["tracker_entitlement_hours"],
            expected.ZERO_HOURS_ACCRUAL,
        )

    def test_employee_starting_exactly_on_reference_fy_start_uses_snapshot(self):
        """An employee starting on 1 April qualifies for the snapshot."""
        name = "April first starter"

        self.employees = [
            scenarios.employee(name, date(2025, 4, 1), 20)
        ]

        hours = 20 * 365 / 7

        self.records = [
            self.payroll_record(name, 2025, hours),
            self.payroll_record(name, 2026, hours),
        ]

        results, excluded = self.calculate()
        result = self.find_result(results, name)

        self.assertEqual(excluded, [])
        self.assertFalse(result["accrual_based"])

        self.assertAlmostEqual(
            result["effective_average_weekly_hours"],
            20.0,
        )

        self.assertAlmostEqual(
            result["tracker_entitlement_hours"],
            expected.STANDARD_FULL_YEAR_ENTITLEMENT,
        )

    def test_employee_starting_one_day_after_reference_fy_start_uses_accrual(self):
        """An employee starting on 2 April does not qualify for the snapshot."""
        name = "April second starter"

        self.employees = [
            scenarios.employee(name, date(2025, 4, 2), 20)
        ]

        current_year_hours = 20 * 365 / 7
        reference_year_hours = 20 * 364 / 7

        self.records = [
            self.payroll_record(name, 2025, reference_year_hours),
            self.payroll_record(name, 2026, current_year_hours),
        ]

        results, excluded = self.calculate()
        result = self.find_result(results, name)

        self.assertEqual(excluded, [])
        self.assertTrue(result["accrual_based"])

        self.assertAlmostEqual(
            result["current_fy_accrued_holiday"],
            expected.ZERO_HOURS_ACCRUAL,
        )

        self.assertAlmostEqual(
            result["tracker_entitlement_hours"],
            expected.ZERO_HOURS_ACCRUAL,
        )

    def test_holiday_taken_reduces_remaining_balance(self):
        """Holiday already taken reduces the remaining balance."""
        name = "Employee with holiday taken"

        self.employees = [
            scenarios.employee(name, date(2024, 4, 1), 20)
        ]

        hours = 20 * 365 / 7
        holiday_taken = 12.0

        self.records = [
            self.payroll_record(name, 2025, hours),
            self.payroll_record(
                name,
                2026,
                hours,
                holiday_hours=holiday_taken,
            ),
        ]

        results, excluded = self.calculate()
        result = self.find_result(results, name)

        self.assertEqual(excluded, [])

        self.assertAlmostEqual(
            result["tracker_entitlement_hours"],
            112.0,
        )

        self.assertAlmostEqual(
            result["remaining_holiday_hours"],
            100.0,
        )

    def test_holiday_taken_last_year_does_not_reduce_entitlement(self):
        """Using a full year's leave must not lower next year's entitlement."""
        name = "Used all leave last year"

        self.employees = [
            scenarios.employee(name, date(2024, 4, 1), 20)
        ]

        paid_hours = 20 * 365 / 7

        self.records = [
            self.payroll_record(
                name, 2025, paid_hours - 112, holiday_hours=112
            ),
        ]

        results, _ = self.calculate()
        result = self.find_result(results, name)

        self.assertAlmostEqual(
            result["effective_average_weekly_hours"], 20.0
        )
        self.assertAlmostEqual(result["tracker_entitlement_hours"], 112.0)

    def test_april_first_starter_uses_snapshot_with_unpaid_weeks(self):
        """
        An employee starting exactly on 1 April qualifies for the snapshot.
        Unpaid weeks are included in the reference-year average.
        """
        name = "April first unpaid weeks employee"

        # Exactly the first day of the reference financial year.
        self.employees = [
            scenarios.employee(name, date(2025, 4, 1), 20)
        ]

        # Equivalent to averaging 10 hours across the entire 365-day FY.
        # This represents roughly half the year working 20 hours
        # and half the year working zero hours.
        reference_hours = 10 * 365 / 7

        self.records = [
            self.payroll_record(name, 2025, reference_hours),
        ]

        results, excluded = self.calculate()
        result = self.find_result(results, name)

        self.assertEqual(excluded, [])

        # 1 April must qualify for the snapshot method.
        self.assertFalse(result["accrual_based"])

        # Unpaid weeks must remain in the averaging period.
        self.assertAlmostEqual(
            result["effective_average_weekly_hours"],
            10.0,
        )

        # 10 average weekly hours × 5.6 weeks.
        self.assertAlmostEqual(
            result["tracker_entitlement_hours"],
            56.0,
        )


    def test_varying_hours_across_reference_year_uses_full_year_average(self):
        self.employees = [
            scenarios.employee(
                "Varying Hours",
                date(2024, 4, 1),
                40,
            )
        ]

        # First half of the reference year: 10 hours/week.
        first_half_hours = 10 * (365 / 7) / 2

        # Second half of the reference year: 30 hours/week.
        second_half_hours = 30 * (365 / 7) / 2

        self.records = [
            self.payroll_record(
                "Varying Hours", 2025, first_half_hours
            ),
            self.payroll_record(
                "Varying Hours", 2025, second_half_hours
            ),
            self.payroll_record(
                "Varying Hours", 2026, 20 * (365 / 7)
            ),
        ]

        results, excluded = self.calculate()
        result = self.find_result(results, "Varying Hours")

        self.assertAlmostEqual(
            result["effective_average_weekly_hours"],
            20,
            places=2,
        )
        self.assertAlmostEqual(
            result["tracker_entitlement_hours"],
            112,
            places=2,
        )
        self.assertFalse(result["accrual_based"])

    def test_leaver_is_prorated_to_inclusive_leaving_date(self):
        """A leaver's entitlement includes their final employed day."""
        name = "September leaver"
        leave_date = date(2026, 9, 30)
        self.employees = [{
            "name": name,
            "start_date": date(2024, 4, 1).isoformat(),
            "date_left": leave_date.isoformat(),
            "contracted_weekly_hours": 20,
        }]

        reference_hours = 20 * 365 / 7
        current_employed_days = (
            leave_date - date(2026, 4, 1)
        ).days + 1
        current_hours = 20 * current_employed_days / 7

        self.records = [
            self.payroll_record(name, 2025, reference_hours),
            self.payroll_record(name, 2026, current_hours),
        ]

        results, excluded = self.calculate()
        result = self.find_result(results, name)

        self.assertEqual(excluded, [])
        self.assertTrue(result["has_left"])
        self.assertEqual(result["date_left"], "2026-09-30")

        expected_prorated_entitlement = (
            20 * engine.ANNUAL_HOLIDAY_WEEKS
            * current_employed_days / 365
        )
        self.assertAlmostEqual(
            result["contractual_yearly_entitlement_hours"],
            expected_prorated_entitlement,
        )

    def test_future_leave_date_is_still_active_at_cutoff(self):
        """A future leaving date must not classify the employee as a leaver yet."""
        name = "Future leaver"
        self.employees = [{
            "name": name,
            "start_date": date(2024, 4, 1).isoformat(),
            "end_date": date(2027, 1, 15).isoformat(),
            "contracted_weekly_hours": 20,
        }]

        reference_hours = 20 * 365 / 7
        current_days_to_cutoff = (
            date(2026, 10, 31) - date(2026, 4, 1)
        ).days + 1
        current_hours = 20 * current_days_to_cutoff / 7

        self.records = [
            self.payroll_record(name, 2025, reference_hours),
            self.payroll_record(name, 2026, current_hours),
        ]

        # Run at 31 October 2026, before the recorded leaving date.
        with (
            patch.object(
                engine,
                "load_employee_data",
                return_value=self.employees,
            ),
            patch.object(
                engine,
                "load_payroll_records",
                return_value=self.records,
            ),
            patch.object(
                engine,
                "load_special_case_periods",
                return_value=self.special_cases,
            ),
            patch.object(engine.settings, "DEBUG_MODE", True),
        ):
            results, excluded = engine.calculate_employee_ytd_results(
                financial_year_start_year=scenarios.CURRENT_FY_START_YEAR,
                payroll_cutoff_date=date(2026, 10, 31),
            )

        result = self.find_result(results, name)

        self.assertEqual(excluded, [])
        self.assertFalse(result["has_left"])
        self.assertIsNone(result["date_left"])
        self.assertAlmostEqual(
            result["contractual_yearly_entitlement_hours"],
            20 * engine.ANNUAL_HOLIDAY_WEEKS,
        )



if __name__ == "__main__":
    unittest.main()
