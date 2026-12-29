# Golden calculation tests

These tests use tiny, hand-written payroll datasets. They do not use the random
employee generator and they do not calculate expected values with the production
engine.

## Install / run

Run from the project root:

```bash
python -m unittest discover -s tests/golden -v
```

The tests import `ingestion.calculate_metrics`, so keep this folder inside the
project's existing `tests/` directory.

## What they cover

- Leave accrues at 12.07% of this year's hours, for everyone
- Rounding on each payroll
- Estimates: full financial year, past 12 months, or none
- Contracted minimum leave for fixed-hours staff
- Leavers, starters and special cases

Answers are worked out by hand in each test. Financial years are 1 April to
31 March, and the dates are fixed, so the tests do not depend on today's date.
