# Annual Leave Engine Tests

This folder contains the disposable payroll generator and simple checks for
the annual-leave calculation engine.

## Files

- `test_employee_info.json` — the fixed 33 employee profiles.
- `json_importer.py` — creates payroll months and payroll records from those
  profiles. The seed changes generated payroll variation, not the people.
- `test_runner.py` — runs the real calculation engine and checks its results.
- `golden/` — small worked examples with answers calculated by hand.
- `expected_results.py` — old values from the previous rules. Not used.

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

The standard seed is `612672`. Every seed runs the same checks.

## What the checks mean

1. **Employee list:** everyone employed this financial year appears exactly
   once, either in the results or the exclusion log.
2. **Calculation checks:** hours, leave accrued, leave taken and remaining are
   worked out again from the database and compared with the engine.
3. **Estimate checks:** only staff with 1+ year have an estimate, and it uses
   the right period.
4. **High-hours check:** Michael Brown's weekly average is above 48 hours.
5. **Repeatability:** rebuilding the database with the same seed gives the
   same calculation results.

If a business rule changes, work out the new expected answer by hand before
changing a test. Do not simply copy a new result from a failed run.

## Dependencies

The project already uses `openpyxl`. The test scripts use only the Python
standard library plus the project's existing calculation engine.
