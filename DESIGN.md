# DESIGN.md

AI disclosure (applies to every TODO below): the implementations and first
drafts of these notes were produced with an AI assistant (Claude). I reviewed
each function against the assignment spec, adjusted edge-case behavior where
noted, and verified everything with the pytest suite in `tests/` (78 cases),
which I ran locally with `pytest -q`.

## TODO 1 — AgRef.set

Mirrors the given `get`, but writes with `_F64.pack_into` directly into the
vector's buffer rather than adding a setter on AgVector — the point of AgRef is
pointer-like write-through, so it should touch the raw slot. I re-check bounds
on every `set` even though `at_ref` validates at creation: the ref holds an
index, not an address, so a stale ref into a shrunk/changed vector is the kind
of dangling-pointer bug this guards against. `float(value)` coerces ints so
`struct` doesn't reject them.

## TODO 2 — AgVector.push_back

Grow-then-pack: check `_size == _capacity` first, then `pack_into` at offset
`_size * 8`, then increment size. Incrementing before packing was the rejected
ordering — an exception in `pack_into` (e.g. a non-numeric value) would leave
the vector claiming a slot that was never written. Growth happens *before* the
write so we never pack past the buffer.

## TODO 3 — AgVector.at

Bounds check against `_size` (not `_capacity`) then `unpack_from` — capacity
slots beyond size hold uninitialized zero bytes and must not be readable. I
raise `IndexError` to match the given `at_ref`, and rejected supporting
negative Python-style indices: this class deliberately simulates a C++ vector,
where `v[-1]` is UB, so cleanly failing is truer to the exercise.

## TODO 4 — AgVector._grow

Doubling, not fixed-increment growth: doubling gives amortized O(1) push_back
(each element is copied O(1) times on average), while `capacity += k` makes n
pushes O(n²) total. Copy is a single slice assignment of the live bytes
(`_size * 8`) into a fresh bytearray — only live data is copied, and the slice
copy is one memcpy-style operation instead of a byte loop. Because `__init__`
clamps capacity to ≥ 1, doubling can never get stuck at zero.

## TODO 5 — StrRef.slice

Returns a new StrRef over the same owner with absolute offsets
`_start + rel_start / rel_end` — no bytes copied, which the tests prove by
mutating the owner and observing the change through the sub-view. Bounds are
validated as `0 <= rel_start <= rel_end <= length()` before constructing, so a
bad slice fails loudly instead of producing a silently-clamped or inverted
view (the rejected alternative was Python-slice-style clamping, which hides
caller bugs).

## TODO 6 — StrRef.trim_ascii_in_place

Two while loops move `_start` forward and `_end` backward past bytes 32/9 —
mutating only the bounds, never the owner, since other refs may share it. The
`_end > _start` guard in the second loop makes the all-whitespace case collapse
to an empty view instead of crossing the pointers. I trim exactly space and
tab as specified, not `\r` — a rejected generalization, since CRLF handling
belongs to the caller and the spec names bytes 32 and 9 only.

## TODO 7 — StrRef.parse_f64

I validate the view's bytes against a numeric whitelist (digits, `+ - . e E`)
and then delegate to `float()` for the actual conversion. Writing a manual
mantissa/exponent parser was rejected: hand-rolled float parsing is a classic
source of last-ulp precision bugs, and the exercise is about view semantics,
not decimal-to-binary conversion. The whitelist exists because bare `float()`
is too permissive — it accepts `'inf'`, `'nan'`, `'1_0'`, and padded
whitespace, none of which are valid in a sensor CSV field. Malformed
combinations that pass the whitelist (`'1.2.3'`, `'1e'`) still fail in
`float()` and are re-raised as a clean ValueError.

## TODO 8 — str_ref_split

Iterative: `find_byte` on the remaining view, emit `slice(0, idx)`, continue
with `slice(idx+1, ...)`. This reuses the two given/implemented primitives
instead of re-scanning the owner with manual index arithmetic (the rejected
alternative — more code and a second set of off-by-one opportunities).
Empty segments are preserved (`b"a,,b"` → three parts) rather than skipped,
because `parse_sample_line` counts fields to validate the line — collapsing
empties would turn a malformed `1,,2` into a shape error it can't distinguish.

## TODO 9 — partition_by_parity

Integrality is checked with `float.is_integer()` *before* any parity test, so
`2.5` raises instead of being silently truncated to an even 2 — checking order
matters here. It also rejects `inf`/`nan` for free (neither is an integer).
Parity uses Python's `int(v) % 2`, which is already correct for negatives
(-4 → 0, -3 → 1) because Python's modulo returns a non-negative result for a
positive divisor — no `abs()` needed (rejected as redundant). Both outputs are
AgVectors filled in one pass, preserving relative order by construction.

## TODO 10 — haversine_m

Standard haversine with `asin(sqrt(a))`, after validating all four coordinates
against the spec ranges. Two deliberate choices: `a` is clamped to [0, 1]
because floating-point error on near-antipodal points can push it a few ulps
past 1 and make `sqrt`/`asin` blow up; and I kept `asin` rather than switching
to the `atan2` formulation — `atan2` is marginally more stable for antipodal
points, but for field-scale distances (metres to kilometres) the difference is
below sensor noise and `asin` matches the formula as written in the assignment.

## TODO 11 — idw_weights

Two-phase: one validation pass over the distances (non-negative, and record the
first exact 0), then either the exact-hit vector (1 on that index, 0
elsewhere) or raw weights `1/(d+ε)^p` normalized in a second pass. The
exact-hit rule must be checked *before* computing weights — with ε=1 a zero
distance still yields a finite weight, so without the early check a
co-located sample would be blended instead of dominating. With several exact
zeros I give all weight to the first, matching "that index only".
Normalization writes through `at_ref().set()` — the intended AgRef use — rather
than building a second vector. Empty input raises rather than returning an
empty vector, since weights that sum to 1 are impossible.

## TODO 12 — allocate_field_budget

Binary search on the scale factor f rather than the closed-form
`f = budget / total`: because each scaled rate is rounded to 0.5 kg/ha *before*
the total is computed, total(f) is a step function, and the closed-form factor
can land the rounded total just over budget (or waste budget). Since total(f)
is nondecreasing in f, I bisect (0, 1] for the largest f whose rounded total
fits, which also maximizes applied nitrogen under the cap — agronomically the
right objective. 100 iterations is far past float precision. After the search,
`BudgetInfeasible` is raised if any rounded rate sits below `min_rate_kg_ha`
(both constraints tighten in the same direction, so if the best feasible-budget
f violates the floor, no f works). Edge case knowingly decided: if the
*unscaled* rates already fit the budget but a zone is below `min_rate_kg_ha`,
I raise BudgetInfeasible too — f ≤ 1 can only lower rates, so the floor is
unsatisfiable; scaling *up* to meet the floor would exceed the prescription and
isn't what the spec's f ∈ (0, 1] allows.
