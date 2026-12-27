
"""Run simple tests against the annual-leave calculation engine.

Run from the main project folder:

    python tests/test_runner.py
    python tests/test_runner.py --seed 284731
    python tests/test_runner.py --seeds 612672 224831 284731
"""

import argparse
import json
import math
import sys
from datetime import date
from pathlib import Path

# Add the project and tests folders so Python can find our modules.
PROJECT_ROOT = Path(__file__).resolve().parent.parent
TESTS_FOLDER = Path(__file__).resolve().parent

sys.path.insert(0, str(PROJECT_ROOT))
sys.path.insert(0, str(TESTS_FOLDER))

from config import settings
from ingestion import calculate_metrics as engine
import json_importer


TEST_DATABASE = (TESTS_FOLDER / "test.db").resolve()
REAL_DATABASE = (PROJECT_ROOT / "database" / "payroll.db").resolve()

TOLERANCE = 0.000001


def check(condition, message):
    """Stop the test and explain what failed."""
    if not condition:
        raise AssertionError(message)


def load_fixture():
    """Read the employee profiles and payroll date settings."""
    return json.loads(
        json_importer.JSON_PATH.read_text(encoding="utf-8")
    )


def get_test_period():
    """Use the fixture's final date to select the financial year and cutoff."""
    data = load_fixture()
    cutoff_date = date.fromisoformat(data["dataset"]["end_date"])

    # UK financial years start on 1 April.
    if cutoff_date.month >= 4:
        financial_year_start_year = cutoff_date.year
    else:
        financial_year_start_year = cutoff_date.year - 1

    return financial_year_start_year, cutoff_date


def build_and_calculate(seed):
    """Rebuild test.db and run the real calculation engine."""

    # Make sure the test database is not the live payroll database.
    check(
        TEST_DATABASE != REAL_DATABASE,
        "Safety check failed: test.db points at the production database."
    )

    # Generate a fresh test database using the selected seed.
    summary = json_importer.populate(seed=seed)

    check(
        Path(summary["database_path"]).resolve() == TEST_DATABASE,
        "The generator created the database in an unexpected location."
    )

    check(
        summary["employee_count"] == 33,
        f"Expected 33 employees, found {summary['employee_count']}."
    )

    # Your calculation engine selects the test database using DEBUG_MODE.
    settings.DEBUG_MODE = True

    # Make sure the engine is configured to use the database we generated.
    check(
        engine.TEST_DATABASE_PATH.resolve() == TEST_DATABASE,
        "The calculation engine is pointing at the wrong test database."
    )

    financial_year_start_year, cutoff_date = get_test_period()

    # Your function takes these two arguments.
    return engine.calculate_employee_ytd_results(
        financial_year_start_year,
        cutoff_date
    )


def check_employee_list(results, excluded):
    """Check that all 33 fixture employees appear exactly once."""

    names = [person["name"] for person in results]
    names += [person["name"] for person in excluded]

    fixture_names = {
        person["name"] for person in load_fixture()["employees"]
    }

    check(
        len(names) == 33,
        f"Expected 33 employees in the results, found {len(names)}."
    )

    check(
        len(set(names)) == 33,
        "An employee is missing or appears more than once."
    )

    check(
        set(names) == fixture_names,
        "The results do not match the 33 employees in the fixture."
    )


def check_calculation_rules(results):
    """Check basic arithmetic and valid numbers for included employees."""

    for person in results:
        name = person["name"]

        number_fields = [
            "effective_average_weekly_hours",
            "contractual_yearly_entitlement_hours",
            "current_fy_accrued_holiday",
            "estimated_holiday_taken_hours",
            "tracker_entitlement_hours",
            "remaining_holiday_hours",
        ]

        # Make sure none of the calculation results are NaN or infinite.
        for field in number_fields:
            check(
                math.isfinite(person[field]),
                f"{name}: {field} is not a valid number."
            )

        entitlement = person["contractual_yearly_entitlement_hours"]
        accrued = person["current_fy_accrued_holiday"]
        tracker = person["tracker_entitlement_hours"]
        taken = person["estimated_holiday_taken_hours"]
        remaining = person["remaining_holiday_hours"]

        check(entitlement >= 0, f"{name}: entitlement is negative.")
        check(accrued >= 0, f"{name}: accrued holiday is negative.")

        # Accrued holiday is based on actual hours in the current FY, while
        # contractual entitlement is a snapshot based on the reference FY.
        # They can legitimately differ, so do not assert accrued <= entitlement.

        # Contracted staff track full entitlement.
        # Accrual-based staff track the amount accrued so far.
        if person["accrual_based"]:
            expected_tracker = accrued
        else:
            expected_tracker = entitlement

        check(
            abs(tracker - expected_tracker) <= TOLERANCE,
            f"{name}: tracker entitlement does not reconcile."
        )

        check(
            abs(remaining - (tracker - taken)) <= TOLERANCE,
            f"{name}: remaining holiday does not reconcile."
        )


def check_high_hours_employee(results):
    """Check that the high-hours example is not limited to 48 hours."""

    person = next(
        (item for item in results if item["name"] == "Michael Brown"),
        None
    )

    check(
        person is not None,
        "Michael Brown was not included in the results."
    )

    average_hours = person["effective_average_weekly_hours"]
    contracted_hours = person["contracted_weekly_hours"] or 0

    # The engine uses whichever is higher: average or contracted hours.
    hours_used = max(average_hours, contracted_hours)

    check(
        average_hours > 48,
        "Michael Brown's average weekly hours did not exceed 48."
    )

    expected_entitlement = (
        hours_used * engine.ANNUAL_HOLIDAY_WEEKS
    )

    actual_entitlement = (
        person["contractual_yearly_entitlement_hours"]
    )

    check(
        abs(actual_entitlement - expected_entitlement) <= TOLERANCE,
        "The engine appears to be capping the high-hours employee at 48."
    )


def check_repeatability(seed, first_results, first_excluded):
    """Run the same seed again and make sure the results are identical."""

    second_results, second_excluded = build_and_calculate(seed)

    check(
        first_results == second_results,
        "The same seed produced different employee results."
    )

    check(
        first_excluded == second_excluded,
        "The same seed produced different exclusion results."
    )

    print("Repeatability: passed.")


def run_one_seed(seed):
    """Run all general checks for one seed."""

    print(f"\nTesting seed: {seed}")

    results, excluded = build_and_calculate(seed)

    check_employee_list(results, excluded)
    check_calculation_rules(results)
    check_high_hours_employee(results)

    check_repeatability(seed, results, excluded)

    print(
        f"PASS: {len(results)} included, "
        f"{len(excluded)} excluded."
    )


def main():
    parser = argparse.ArgumentParser(description="Run annual-leave calculation tests.")

    parser.add_argument(
        "--seed",
        type=int,
        help="Run one seed instead of the seed in the JSON fixture."
    )

    parser.add_argument(
        "--seeds",
        type=int,
        nargs="+",
        help="Run several seeds, e.g. --seeds 612672 224831 284731."
    )

    args = parser.parse_args()

    if args.seed is not None and args.seeds:
        parser.error("Use --seed or --seeds, not both.")

    if args.seeds:
        seeds = args.seeds
    elif args.seed is not None:
        seeds = [args.seed]
    else:
        seeds = [int(load_fixture()["dataset"]["seed"])]

    try:
        for seed in seeds:
            run_one_seed(seed)

    except Exception as error:
        print(f"\nFAIL: {error}")
        raise SystemExit(1)

    print("\nAll requested test runs passed.")


if __name__ == "__main__":
    main()
