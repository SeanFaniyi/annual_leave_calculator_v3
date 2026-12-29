
"""Run simple tests against the annual-leave calculation engine.

Run from the main project folder:

    python tests/test_runner.py
    python tests/test_runner.py --seed 284731
    python tests/test_runner.py --seeds 612672 224831 284731
"""

import argparse
import json
import math
import sqlite3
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
    settings.ROUND_LEAVE_EACH_PAYROLL = True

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
    """Check that everyone employed this year appears exactly once."""

    start_year, cutoff_date = get_test_period()
    year_start = date(start_year, 4, 1)

    expected_names = {
        person["name"]
        for person in load_fixture()["employees"]
        if date.fromisoformat(person["employment"]["start"]) <= cutoff_date
        and (
            not person["employment"].get("end")
            or date.fromisoformat(person["employment"]["end"]) >= year_start
        )
    }

    names = [person["name"] for person in results]
    names += [person["name"] for person in excluded]

    check(
        len(set(names)) == len(names),
        "An employee appears more than once."
    )

    check(
        set(names) == expected_names,
        "The results do not match the employees who worked this year: "
        f"{sorted(set(names) ^ expected_names)}"
    )


def check_calculation_rules(results):
    """Work the figures out again from the database and compare them."""

    start_year, cutoff_date = get_test_period()

    connection = sqlite3.connect(TEST_DATABASE)
    rows = connection.execute(
        """
        SELECT employee_name, effective_hours, holiday_pay, expected_rate
        FROM payroll_records
        JOIN payroll_months ON payroll_months.id = payroll_month_id
        WHERE cutoff_date BETWEEN ? AND ?
        """,
        (date(start_year, 4, 1).isoformat(), cutoff_date.isoformat()),
    ).fetchall()
    connection.close()

    for person in results:
        name = person["name"]
        mine = [row for row in rows if row[0] == name]

        # 12.07% of each payroll, rounded to the nearest hour.
        accrued = sum(int(row[1] * 0.1207 + 0.5) for row in mine)
        taken = sum(row[2] / row[3] for row in mine if row[3])

        for label, actual, expected in (
            ("hours worked", person["hours_worked"],
             sum(row[1] for row in mine)),
            ("leave accrued", person["leave_accrued_hours"], accrued),
            ("leave taken", person["leave_taken_hours"], taken),
            ("accrued remaining", person["accrued_remaining_hours"],
             accrued - taken),
        ):
            check(
                math.isfinite(actual) and abs(actual - expected) <= TOLERANCE,
                f"{name}: {label} is {actual}, expected {expected}."
            )

        start = date.fromisoformat(person["start_date"])
        has_year = start.replace(year=start.year + 1) <= cutoff_date
        estimate = person["estimate"]

        check(
            bool(estimate) == has_year,
            f"{name}: only staff with 1+ year should have an estimate."
        )

        if estimate:
            full_year = start <= date(start_year - 1, 4, 1)
            check(
                estimate["basis"] == (
                    "Full fin year" if full_year else "Past 12 months"
                ),
                f"{name}: the estimate is based on the wrong period."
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

    check(
        person["estimate"]["average_weekly_hours"] > 48,
        "Michael Brown's average weekly hours did not exceed 48."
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
