# Annual Leave Engine Tests

This folder contains the disposable payroll generator and simple checks for
the annual-leave calculation engine.

## Files

- `test_employee_info.json` — the fixed 33 employee profiles.
- `json_importer.py` — creates payroll months and payroll records from those
  profiles. The seed changes generated payroll variation, not the people.
- `test_runner.py` — runs the real calculation engine and checks its results.
- `expected_results.py` — fixed regression values for six example employees
  and the two special-case exclusions.

The test database (`test.db`) is created automatically. It is disposable and
is not included in this folder.

## Run the tests

Run these commands from the main project folder:

```bash
python tests/test_runner.py
```

Run one different seed:

```bash
python tests/test_runner.py --seed 284731
```

Run several seeds:

```bash
python tests/test_runner.py --seeds 612672 224831 284731
```

The standard seed is `612672`. Only that seed uses the fixed golden results.
Other seeds still run the employee-count, calculation, high-hours and
repeatability checks.

## What the checks mean

1. **Employee list:** all 33 configured employees appear exactly once,
   either in the included results or the exclusion log.
2. **Calculation checks:** the results contain valid numbers and the basic
   entitlement, accrual and remaining-hours arithmetic reconciles.
3. **High-hours check:** Michael Brown's weekly average is above 48 hours and
   his entitlement is not capped at 48.
4. **Golden results:** six saved results are compared against the standard
   seed. These are regression baselines for the current engine and fixture.
5. **Repeatability:** rebuilding the database with the same seed gives the
   same calculation results.

## Important note about expected results

Golden results are useful for catching accidental changes. They are not a
substitute for checking the underlying payroll policy. If a business rule
changes, verify the new expected answer independently before updating
`expected_results.py`. Do not simply copy a new result from a failed run.

## Dependencies

The project already uses `openpyxl`. The test scripts use only the Python
standard library plus the project's existing calculation engine.
