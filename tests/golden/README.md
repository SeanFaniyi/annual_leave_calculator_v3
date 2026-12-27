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

## Important

The tests deliberately patch the engine's three data-loading functions. This
keeps each scenario small and makes its inputs visible in the test itself.

Some tests may initially fail against the current engine. That is useful: a
golden test is supposed to expose a mismatch between the agreed business rule
and the implementation. In particular, the zero-hours snapshot and uncapped
hours scenarios are included because those rules have been explicitly agreed.

Financial years are 1 April to 31 March. Test dates are fixed and do not depend
on today's date.
