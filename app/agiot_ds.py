"""Custom data structures — complete TODO sections only.

Pointer / reference semantics (Python simulation):
  - AgVector: manual contiguous buffer (NO list, tuple, or array module inside AgVector)
  - AgRef: mutable reference into one AgVector slot (like T* dereference)
  - StrRef: non-owning view into a parent bytearray (like std::string_view)

Use struct.pack / struct.unpack for f64 storage in AgVector.

Some methods are already implemented (marked DONE) as a style reference —
they show the pattern the TODO methods should follow. Leave them as-is.
"""

from __future__ import annotations

import struct

_F64 = struct.Struct("d")


class AgRef:
    """Mutable reference to one f64 slot inside an AgVector (pointer-like)."""

    def __init__(self, vector: AgVector, index: int) -> None:
        self._vector = vector
        self._index = index

    def get(self) -> float:
        # DONE — read through vector at index.
        return self._vector.at(self._index)

    def set(self, value: float) -> None:
        # TODO 1: write through vector at index.
        if not (0 <= self._index < self._vector._size):
            raise IndexError("index out of range")
        _F64.pack_into(self._vector._data, self._index * 8, float(value))


class AgVector:
    """Custom resizable f64 vector — do not use list/tuple/array module internally."""

    def __init__(self, capacity: int = 4) -> None:
        # DONE — allocate a raw f64 buffer.
        self._size = 0
        self._capacity = max(int(capacity), 1)
        self._data = bytearray(self._capacity * 8)

    def size(self) -> int:
        # DONE.
        return self._size

    def push_back(self, value: float) -> None:
        # TODO 2: grow if full, then append f64.
        if self._size == self._capacity:
            self._grow()
        _F64.pack_into(self._data, self._size * 8, float(value))
        self._size += 1

    def at(self, index: int) -> float:
        # TODO 3: bounds check, unpack f64 at index.
        if not (0 <= index < self._size):
            raise IndexError("index out of range")
        return _F64.unpack_from(self._data, index * 8)[0]

    def at_ref(self, index: int) -> AgRef:
        # DONE — bounds check then hand back a reference into this vector.
        if not (0 <= index < self._size):
            raise IndexError("index out of range")
        return AgRef(self, index)

    def _grow(self) -> None:
        # TODO 4: double capacity, copy raw bytes to new bytearray.
        self._capacity *= 2
        new_data = bytearray(self._capacity * 8)
        new_data[: self._size * 8] = self._data[: self._size * 8]
        self._data = new_data


class StrRef:
    """Non-owning byte view into owner buffer — mutating owner affects all refs."""

    __slots__ = ("_owner", "_start", "_end")

    def __init__(self, owner: bytearray, start: int, end: int) -> None:
        self._owner = owner
        self._start = start
        self._end = end

    def length(self) -> int:
        return self._end - self._start

    def slice(self, rel_start: int, rel_end: int) -> StrRef:
        # TODO 5: return new StrRef into same owner (no copy).
        if not (0 <= rel_start <= rel_end <= self.length()):
            raise IndexError("slice bounds out of range")
        return StrRef(self._owner, self._start + rel_start, self._start + rel_end)

    def find_byte(self, byte_val: int) -> int:
        """Return index relative to this view, or -1. byte_val is 0-255 (e.g. ord(','))."""
        # DONE.
        if not (0 <= byte_val <= 255):
            raise ValueError("byte_val out of range")
        for i in range(self._start, self._end):
            if self._owner[i] == byte_val:
                return i - self._start
        return -1

    def trim_ascii_in_place(self) -> None:
        """Shrink view to trim ASCII space (32) and tab (9) at both ends — mutates bounds only."""
        # TODO 6
        while self._start < self._end and self._owner[self._start] in (32, 9):
            self._start += 1
        while self._end > self._start and self._owner[self._end - 1] in (32, 9):
            self._end -= 1

    def parse_f64(self) -> float:
        """Parse ASCII float from view (e.g. b'46.250'). Raise ValueError if invalid."""
        # TODO 7
        if self.length() == 0:
            raise ValueError("empty field")
        # Restrict to plain numeric syntax: digits, sign, dot, exponent marker.
        # This rejects float()-isms like 'inf', 'nan', '1_0', and inner whitespace.
        for i in range(self._start, self._end):
            b = self._owner[i]
            if not (48 <= b <= 57 or b in (43, 45, 46, 101, 69)):  # 0-9 + - . e E
                raise ValueError("invalid float literal")
        try:
            return float(bytes(self._owner[self._start : self._end]))
        except ValueError:
            raise ValueError("invalid float literal") from None

    def bytes_eq(self, literal: bytes) -> bool:
        # DONE — compare view to literal without allocating a str.
        if len(literal) != self.length():
            return False
        for i, b in enumerate(literal):
            if self._owner[self._start + i] != b:
                return False
        return True


def str_ref_split(view: StrRef, sep_byte: int) -> list[StrRef]:
    """Split view by separator byte; return non-owning refs (no str.split)."""
    # TODO 8
    parts: list[StrRef] = []
    rest = view
    while True:
        idx = rest.find_byte(sep_byte)
        if idx == -1:
            parts.append(rest)
            return parts
        parts.append(rest.slice(0, idx))
        rest = rest.slice(idx + 1, rest.length())


def parse_sample_line(view: StrRef) -> tuple[float, float, float]:
    """Parse 'lat,lon,rate_kg_ha' from a line ref. Uses str_ref_split + parse_f64.

    DONE — a worked example of composing the StrRef pieces above. It calls
    your trim_ascii_in_place / str_ref_split / parse_f64, so it will only
    work once those TODOs are correct.
    """
    view.trim_ascii_in_place()
    parts = str_ref_split(view, ord(","))
    if len(parts) != 3:
        raise ValueError("expected lat,lon,rate")
    lat = parts[0].parse_f64()
    lon = parts[1].parse_f64()
    rate = parts[2].parse_f64()
    if rate < 0:
        raise ValueError("rate must be non-negative")
    return lat, lon, rate


def partition_by_parity(values: AgVector) -> tuple[AgVector, AgVector]:
    """Split values into (evens, odds) AgVectors, preserving relative order.

    Parity is by integer value: -4 is even, -3 is odd, 0 is even. Raise
    ValueError if any value is not a whole number (e.g. 2.5). Must read
    `values` via .at()/.size() and return two AgVector — not list.
    """
    # TODO 9
    evens = AgVector()
    odds = AgVector()
    for i in range(values.size()):
        value = values.at(i)
        if not value.is_integer():
            raise ValueError("value is not a whole number")
        if int(value) % 2 == 0:
            evens.push_back(value)
        else:
            odds.push_back(value)
    return evens, odds
