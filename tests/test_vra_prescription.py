"""Tests for app/vra_prescription.py — haversine, decay, IDW, interpolation, budget."""

import math

import pytest

from app.agiot_ds import AgVector
from app.vra_prescription import (
    BudgetInfeasible,
    EARTH_RADIUS_M,
    SoilSample,
    allocate_field_budget,
    decayed_soil_credit_kg_ha,
    effective_n_rate_kg_ha,
    haversine_m,
    idw_weights,
    interpolate_rate_kg_ha,
    load_samples_from_buffer,
    round_to_half_kg,
)


def vec(values) -> AgVector:
    v = AgVector()
    for x in values:
        v.push_back(x)
    return v


def to_list(v: AgVector) -> list[float]:
    return [v.at(i) for i in range(v.size())]


# round_to_half_kg


@pytest.mark.parametrize(
    "raw,expected",
    [(10.3, 10.5), (10.76, 11.0), (10.25, 10.5), (10.74, 10.5), (10.0, 10.0), (0.24, 0.0)],
)
def test_round_to_half_kg(raw, expected):
    assert round_to_half_kg(raw) == expected


# haversine_m


def test_haversine_same_point_is_zero():
    assert haversine_m(46.25, -63.13, 46.25, -63.13) == 0.0


def test_haversine_one_degree_longitude_at_equator():
    expected = EARTH_RADIUS_M * math.pi / 180.0  # ~111.19 km
    assert haversine_m(0.0, 0.0, 0.0, 1.0) == pytest.approx(expected, rel=1e-9)


def test_haversine_equator_to_pole_quarter_circumference():
    expected = EARTH_RADIUS_M * math.pi / 2.0
    assert haversine_m(0.0, 0.0, 90.0, 0.0) == pytest.approx(expected, rel=1e-9)


def test_haversine_is_symmetric():
    d1 = haversine_m(46.2, -63.1, 46.3, -63.4)
    d2 = haversine_m(46.3, -63.4, 46.2, -63.1)
    assert d1 == pytest.approx(d2, rel=1e-12)


@pytest.mark.parametrize(
    "args",
    [(91.0, 0.0, 0.0, 0.0), (-91.0, 0.0, 0.0, 0.0), (0.0, 181.0, 0.0, 0.0), (0.0, 0.0, 0.0, -180.5)],
)
def test_haversine_rejects_out_of_range_coords(args):
    with pytest.raises(ValueError):
        haversine_m(*args)


# decayed_soil_credit_kg_ha (DONE)


def test_decay_zero_days_is_identity():
    assert decayed_soil_credit_kg_ha(40.0, 0) == 40.0


def test_decay_one_half_life_halves():
    assert decayed_soil_credit_kg_ha(40.0, 180) == pytest.approx(20.0)


@pytest.mark.parametrize("kwargs", [
    {"credit_kg_ha": -1.0, "days_since_sample": 0},
    {"credit_kg_ha": 1.0, "days_since_sample": -1},
    {"credit_kg_ha": 1.0, "days_since_sample": 1, "half_life_days": 0.0},
])
def test_decay_rejects_bad_inputs(kwargs):
    with pytest.raises(ValueError):
        decayed_soil_credit_kg_ha(**kwargs)


# idw_weights


def test_idw_returns_agvector_summing_to_one():
    weights = idw_weights(vec([100.0, 300.0, 50.0]))
    assert isinstance(weights, AgVector)
    assert sum(to_list(weights)) == pytest.approx(1.0)


def test_idw_matches_formula():
    weights = idw_weights(vec([100.0, 300.0]), power=2.0, epsilon_m=1.0)
    raw = [1.0 / 101.0**2, 1.0 / 301.0**2]
    total = sum(raw)
    assert to_list(weights) == pytest.approx([raw[0] / total, raw[1] / total])


def test_idw_closer_sample_gets_larger_weight():
    weights = to_list(idw_weights(vec([10.0, 1000.0])))
    assert weights[0] > weights[1]


def test_idw_exact_hit_puts_unit_weight_on_that_index_only():
    weights = to_list(idw_weights(vec([50.0, 0.0, 200.0])))
    assert weights == [0.0, 1.0, 0.0]


def test_idw_exact_hit_first_zero_wins_with_multiple_zeros():
    weights = to_list(idw_weights(vec([0.0, 0.0, 5.0])))
    assert weights == [1.0, 0.0, 0.0]


def test_idw_rejects_empty_negative_and_bad_params():
    with pytest.raises(ValueError):
        idw_weights(vec([]))
    with pytest.raises(ValueError):
        idw_weights(vec([-1.0]))
    with pytest.raises(ValueError):
        idw_weights(vec([1.0]), power=0.0)
    with pytest.raises(ValueError):
        idw_weights(vec([1.0]), epsilon_m=0.0)


# interpolate_rate_kg_ha (DONE)


def test_interpolate_exact_hit_returns_that_sample_rate():
    samples = [SoilSample(46.0, -63.0, 120.0), SoilSample(46.5, -63.5, 60.0)]
    assert interpolate_rate_kg_ha(samples, 46.0, -63.0) == 120.0


def test_interpolate_blended_rate_between_samples():
    samples = [SoilSample(46.0, -63.0, 100.0), SoilSample(46.2, -63.0, 50.0)]
    rate = interpolate_rate_kg_ha(samples, 46.1, -63.0)
    assert 50.0 <= rate <= 100.0
    assert (rate * 2).is_integer()  # half-kg step


def test_interpolate_rejects_empty_and_bad_coords():
    with pytest.raises(ValueError):
        interpolate_rate_kg_ha([], 46.0, -63.0)
    with pytest.raises(ValueError):
        interpolate_rate_kg_ha([SoilSample(46.0, -63.0, 1.0)], 95.0, -63.0)
    with pytest.raises(ValueError):
        interpolate_rate_kg_ha([SoilSample(46.0, -200.0, 1.0)], 46.0, -63.0)


#  load_samples_from_buffer (DONE)


def test_load_samples_multiline_payload():
    # whitespace at line edges is trimmed by parse_sample_line
    payload = bytearray(b"46.1,-63.1,100.5\n\t46.2,-63.2,50 \n46.3,-63.3,0\n")
    samples = load_samples_from_buffer(payload)
    assert [(s.lat, s.lon, s.rate_kg_ha) for s in samples] == [
        (46.1, -63.1, 100.5),
        (46.2, -63.2, 50.0),
        (46.3, -63.3, 0.0),
    ]


def test_load_samples_whitespace_inside_fields_is_invalid():
    # only line edges are trimmed — padding around commas is not
    with pytest.raises(ValueError):
        load_samples_from_buffer(bytearray(b"46.1 , -63.1 ,100\n"))


def test_load_samples_no_trailing_newline_and_empty_payload():
    assert load_samples_from_buffer(bytearray()) == []
    samples = load_samples_from_buffer(bytearray(b"46.1,-63.1,10"))
    assert len(samples) == 1
    assert samples[0].rate_kg_ha == 10.0


def test_load_samples_bad_line_raises():
    with pytest.raises(ValueError):
        load_samples_from_buffer(bytearray(b"46.1,-63.1\n"))


#  effective_n_rate_kg_ha (DONE)


def test_effective_rate_subtracts_decayed_credit_and_clamps():
    # credit 40 decayed one half-life -> 20; 100 - 20 = 80
    assert effective_n_rate_kg_ha(100.0, 40.0, 180) == 80.0
    # large credit clamps at min
    assert effective_n_rate_kg_ha(10.0, 500.0, 0) == 0.0
    # clamped at max
    assert effective_n_rate_kg_ha(500.0, 0.0, 0, max_kg_ha=200.0) == 200.0


# allocate_field_budget


def test_budget_under_budget_returns_rounded_rates_unscaled():
    rates, total = allocate_field_budget(vec([100.0, 50.0]), vec([1.0, 1.0]), budget_kg=200.0)
    assert isinstance(rates, AgVector)
    assert to_list(rates) == [100.0, 50.0]
    assert total == 150.0


def test_budget_over_budget_scales_down_within_budget():
    zone_rates = vec([100.0, 50.0])
    areas = vec([1.0, 1.0])
    rates, total = allocate_field_budget(zone_rates, areas, budget_kg=100.0)
    assert total <= 100.0
    out = to_list(rates)
    # half-kg steps, order preserved, roughly uniform scaling
    assert all((r * 2).is_integer() for r in out)
    assert out[0] > out[1]
    # should not needlessly under-apply: one more 0.5 step on any zone busts the budget
    assert total + 0.5 * min(to_list(areas)) > 100.0


def test_budget_scaling_respects_min_rate():
    rates, total = allocate_field_budget(
        vec([40.0, 40.0]), vec([1.0, 1.0]), budget_kg=60.0, min_rate_kg_ha=20.0
    )
    assert total <= 60.0
    assert all(r >= 20.0 for r in to_list(rates))


def test_budget_infeasible_raises():
    with pytest.raises(BudgetInfeasible):
        allocate_field_budget(
            vec([10.0, 10.0]), vec([1.0, 1.0]), budget_kg=5.0, min_rate_kg_ha=10.0
        )


def test_budget_zero_min_rate_can_scale_to_zero():
    rates, total = allocate_field_budget(vec([10.0]), vec([1.0]), budget_kg=0.0)
    assert to_list(rates) == [0.0]
    assert total == 0.0


def test_budget_rejects_mismatched_lengths_and_bad_values():
    with pytest.raises(ValueError):
        allocate_field_budget(vec([1.0, 2.0]), vec([1.0]), budget_kg=10.0)
    with pytest.raises(ValueError):
        allocate_field_budget(vec([-1.0]), vec([1.0]), budget_kg=10.0)
    with pytest.raises(ValueError):
        allocate_field_budget(vec([1.0]), vec([0.0]), budget_kg=10.0)
    with pytest.raises(ValueError):
        allocate_field_budget(vec([1.0]), vec([1.0]), budget_kg=-1.0)
