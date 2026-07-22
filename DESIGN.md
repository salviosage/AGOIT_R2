# DESIGN.md

For each TODO, write a short entry: the approach you took and why, any
alternative you considered and rejected, and an edge case you specifically
handled (or knowingly left out). A few sentences per TODO is enough — explain
your reasoning, not what the code does (we can already read the code). If you
used AI tools on a TODO, say so and what you changed or verified yourself.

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



## TODO 6 — StrRef.trim_ascii_in_place



## TODO 7 — StrRef.parse_f64



## TODO 8 — str_ref_split



## TODO 9 — partition_by_parity



## TODO 10 — haversine_m



## TODO 11 — idw_weights



## TODO 12 — allocate_field_budget

