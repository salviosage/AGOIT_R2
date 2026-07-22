"""Tests for app/agiot_ds.py — AgVector, AgRef, StrRef, str_ref_split, parity."""

import pytest

from app.agiot_ds import AgRef, AgVector, StrRef, parse_sample_line, partition_by_parity, str_ref_split


#  AgVector


def test_push_back_and_at_roundtrip():
    v = AgVector()
    for x in (1.5, -2.25, 0.0, 3.75):
        v.push_back(x)
    assert v.size() == 4
    assert [v.at(i) for i in range(4)] == [1.5, -2.25, 0.0, 3.75]


def test_grow_preserves_values_past_initial_capacity():
    v = AgVector(capacity=1)
    values = [float(i) * 1.5 for i in range(50)]
    for x in values:
        v.push_back(x)
    assert v.size() == 50
    assert [v.at(i) for i in range(50)] == values


def test_capacity_zero_is_clamped_to_one():
    v = AgVector(capacity=0)
    v.push_back(7.0)
    v.push_back(8.0)
    assert (v.at(0), v.at(1)) == (7.0, 8.0)


@pytest.mark.parametrize("bad_index", [-1, 2, 100])
def test_at_out_of_bounds_raises(bad_index):
    v = AgVector()
    v.push_back(1.0)
    v.push_back(2.0)
    with pytest.raises(IndexError):
        v.at(bad_index)


def test_at_on_empty_vector_raises():
    with pytest.raises(IndexError):
        AgVector().at(0)


def test_agref_set_mutates_underlying_slot():
    v = AgVector()
    v.push_back(1.0)
    v.push_back(2.0)
    ref = v.at_ref(1)
    ref.set(99.5)
    assert v.at(1) == 99.5
    assert ref.get() == 99.5
    assert v.at(0) == 1.0  # neighbour untouched


def test_at_ref_out_of_bounds_raises():
    v = AgVector()
    v.push_back(1.0)
    with pytest.raises(IndexError):
        v.at_ref(1)


def test_agref_stays_valid_across_grow():
    v = AgVector(capacity=1)
    v.push_back(1.0)
    ref = v.at_ref(0)
    for i in range(10):  # forces several _grow reallocations
        v.push_back(float(i))
    ref.set(42.0)
    assert v.at(0) == 42.0


#  StrRef


def make_ref(data: bytes) -> tuple[bytearray, StrRef]:
    owner = bytearray(data)
    return owner, StrRef(owner, 0, len(owner))


def test_slice_shares_owner_no_copy():
    owner, ref = make_ref(b"hello,world")
    sub = ref.slice(6, 11)
    assert sub.bytes_eq(b"world")
    owner[6] = ord("W")  # mutate owner -> view must see it
    assert sub.bytes_eq(b"World")


def test_slice_of_slice_offsets_correctly():
    _, ref = make_ref(b"abcdef")
    inner = ref.slice(1, 5).slice(1, 3)
    assert inner.bytes_eq(b"cd")


@pytest.mark.parametrize("bounds", [(-1, 2), (0, 7), (4, 2)])
def test_slice_bad_bounds_raise(bounds):
    _, ref = make_ref(b"abcdef")
    with pytest.raises(IndexError):
        ref.slice(*bounds)


def test_trim_ascii_in_place_trims_spaces_and_tabs():
    _, ref = make_ref(b" \t 46.25\t ")
    ref.trim_ascii_in_place()
    assert ref.bytes_eq(b"46.25")


def test_trim_all_whitespace_view_becomes_empty():
    _, ref = make_ref(b" \t\t ")
    ref.trim_ascii_in_place()
    assert ref.length() == 0


def test_parse_f64_valid_values():
    for raw, expected in [(b"46.250", 46.25), (b"-1.5", -1.5), (b"2e2", 200.0), (b"7", 7.0)]:
        _, ref = make_ref(raw)
        assert ref.parse_f64() == expected


@pytest.mark.parametrize("raw", [b"", b"abc", b"1.2.3", b"4 6", b"nan", b"inf", b"1_0"])
def test_parse_f64_invalid_raises(raw):
    _, ref = make_ref(raw)
    with pytest.raises(ValueError):
        ref.parse_f64()


def test_str_ref_split_basic():
    _, ref = make_ref(b"46.1,-63.2,120.5")
    parts = str_ref_split(ref, ord(","))
    assert len(parts) == 3
    assert parts[0].bytes_eq(b"46.1")
    assert parts[1].bytes_eq(b"-63.2")
    assert parts[2].bytes_eq(b"120.5")


def test_str_ref_split_empty_segments_kept():
    _, ref = make_ref(b"a,,b,")
    parts = str_ref_split(ref, ord(","))
    assert [p.length() for p in parts] == [1, 0, 1, 0]


def test_str_ref_split_no_separator_returns_whole_view():
    _, ref = make_ref(b"lonely")
    parts = str_ref_split(ref, ord(","))
    assert len(parts) == 1
    assert parts[0].bytes_eq(b"lonely")


def test_parse_sample_line_roundtrip_with_whitespace():
    _, ref = make_ref(b"  46.25,-63.13,120.5\t")
    assert parse_sample_line(ref) == (46.25, -63.13, 120.5)


@pytest.mark.parametrize("raw", [b"1,2", b"1,2,3,4", b"1,2,-5", b"a,b,c"])
def test_parse_sample_line_rejects_bad_lines(raw):
    _, ref = make_ref(raw)
    with pytest.raises(ValueError):
        parse_sample_line(ref)


#  partition_by_parity


def vec(values) -> AgVector:
    v = AgVector()
    for x in values:
        v.push_back(x)
    return v


def to_list(v: AgVector) -> list[float]:
    return [v.at(i) for i in range(v.size())]


def test_partition_negative_zero_positive_preserves_order():
    evens, odds = partition_by_parity(vec([-4.0, -3.0, 0.0, 3.0, 2.0]))
    assert isinstance(evens, AgVector) and isinstance(odds, AgVector)
    assert to_list(evens) == [-4.0, 0.0, 2.0]
    assert to_list(odds) == [-3.0, 3.0]


def test_partition_empty_input():
    evens, odds = partition_by_parity(vec([]))
    assert evens.size() == 0 and odds.size() == 0


@pytest.mark.parametrize("bad", [2.5, -0.1, float("nan"), float("inf")])
def test_partition_rejects_non_integers(bad):
    with pytest.raises(ValueError):
        partition_by_parity(vec([1.0, bad]))
