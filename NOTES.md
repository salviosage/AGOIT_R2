# NOTES

Run: `pip install -r requirements.txt && pytest -q` (78 tests, all passing).

Layout: `app/agiot_ds.py` (TODO 1–9), `app/vra_prescription.py` (TODO 10–12),
`tests/` (two files: data structures, VRA math). Per-TODO reasoning and AI-use
disclosure are in `DESIGN.md`.

Notable decisions:

- `parse_f64` whitelists numeric bytes before `float()`, so `inf`, `nan`,
  `1_0`, and padded fields are rejected; whitespace is only trimmed at line
  edges, matching the given `parse_sample_line`.
- `partition_by_parity` checks integrality before parity, so 2.5 raises
  instead of truncating to "even".
- `allocate_field_budget` binary-searches the scale factor: per-zone 0.5
  rounding makes the total a step function, so the closed-form
  `budget/total` factor can overshoot. Bisection finds the largest feasible
  factor, maximizing applied N under the cap.
- IDW exact-hit is detected before weighting; first zero wins.
