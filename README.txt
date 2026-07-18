AgIoT Round 2 — starter
========================

Contents (no tests — you write tests/):
  README.txt
  DESIGN.md                ← fill in a thought-process entry for each of the 12 TODOs
  requirements.txt
  app/agiot_ds.py          ← TODO 1–9: AgRef.set, AgVector core, StrRef core, partition_by_parity
  app/vra_prescription.py  ← TODO 10–12: haversine_m, idw_weights, allocate_field_budget

12 TODOs total. Everything else in these two files is already implemented — read it,
it's the style/pattern the TODOs should follow, and several DONE functions (e.g.
parse_sample_line, load_samples_from_buffer, interpolate_rate_kg_ha) call your TODO
functions, so they only work once those are correct. Do not modify DONE code.

Part A — Custom structures (pointer / reference style):
  - AgVector: manual f64 buffer (bytearray + struct). NO list/tuple/array inside AgVector.
    You implement: push_back, at, _grow.
  - AgRef: mutable reference into a vector slot (like T*). You implement: set.
  - StrRef: non-owning view into bytearray (like string_view). You implement: slice,
    trim_ascii_in_place, parse_f64, and the module-level str_ref_split.
  - partition_by_parity: split an AgVector into (evens, odds) AgVectors, preserving order.
    Get the negative-number edge cases right (-4 is even, -3 is odd, 0 is even) and reject
    non-integer values with ValueError.

Part B — VRA prescription math:
  - haversine_m: great-circle distance.
  - idw_weights: must use AgVector (not Python list); exact-hit rule at distance 0.
  - allocate_field_budget: must use AgVector; uniform scale + BudgetInfeasible.

Part C — Your pytest suite (required, at least 10 tests of your own):
  - Cover AgVector, AgRef, StrRef, partition_by_parity, and all VRA functions — including
    the DONE ones, since a bug in your TODO code can break them too.
  - Include edge cases: bounds, empty input, ValueError, BudgetInfeasible, IDW exact-hit,
    and partition_by_parity with negative, zero, and positive values.

Grade (your tests): pip install -r requirements.txt && pytest -q
We also run a private grader on your implementation.

DESIGN.md — for each TODO, write a short entry: the approach you took and why, any
alternative you considered and rejected, and an edge case you handled (or knowingly
left out). A few sentences per TODO is enough. There is no live follow-up call — this
is how you show your reasoning, so don't just restate the docstring.

Formulas and rules: assignment docx.
