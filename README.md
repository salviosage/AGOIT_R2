# AgIoT Round 2 — Variable-Rate Nitrogen Prescriptions

Backend take-home implementation. Given sparse soil samples across a field,
this estimates a nitrogen application rate for any point (inverse-distance
weighting), adjusts it for soil nitrogen credit that decays over time, and
scales a whole field's plan down to fit a budget without breaking the
spreader's 0.5 kg/ha step size.

There's no CLI or server here — it's a small Python library
(`app/agiot_ds.py`, `app/vra_prescription.py`) exercised through a pytest
suite (`tests/`). See `EXPLANATION.md` for a full plain-English walkthrough
of the problem and the solutions; `DESIGN.md` for the reasoning behind each
implementation decision.

## Setup

```bash
python3 -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r requirements.txt
```

Works the same in a conda environment — activate your env, then
`pip install -r requirements.txt`. The dependency is just `pytest`.

## Running the tests

```bash
pytest -q
```

That's it — a `pytest.ini` in the repo root sets `pythonpath = .`, so the
`app` package resolves correctly no matter which directory you run `pytest`
from or whether you invoke it as `pytest` or `python -m pytest`.

> **If you ever see `ModuleNotFoundError: No module named 'app'`:** it means
> something in your setup is bypassing that config — e.g. running a test
> file directly as a script (`python tests/test_agiot_ds.py`) instead of
> through pytest. Always run tests via `pytest`, from anywhere inside the
> repo.

78 tests currently cover `AgVector`/`AgRef`/`StrRef`, `partition_by_parity`,
and all the VRA math, including edge cases (bounds, empty input, negative
numbers, `BudgetInfeasible`, IDW's exact-hit rule).

## Using the library directly

There's no app to "run" beyond the tests, but you can exercise it in a
Python shell to sanity-check behavior, e.g.:

```bash
python
```

```python
from app.vra_prescription import SoilSample, interpolate_rate_kg_ha

samples = [
    SoilSample(46.20, -63.10, 100.0),
    SoilSample(46.21, -63.10, 60.0),
]
interpolate_rate_kg_ha(samples, target_lat=46.205, target_lon=-63.10)
```

## Project layout

```
app/
  agiot_ds.py          AgVector, AgRef, StrRef, partition_by_parity
  vra_prescription.py  haversine_m, idw_weights, allocate_field_budget,
                        and the given (DONE) VRA pipeline functions
tests/
  test_agiot_ds.py
  test_vra_prescription.py
pytest.ini              pythonpath = . (see "Running the tests" above)
DESIGN.md                per-TODO reasoning notes
NOTES.md                  short submission summary (<=150 words)
README.txt               original assignment instructions (unmodified)
```
