"""Round 2 take-home — complete TODO sections only.

Uses app/agiot_ds.py (custom AgVector + StrRef) — no Python list for numeric buffers
in idw_weights / allocate_field_budget (AgVector only).

Provided: BudgetInfeasible, EARTH_RADIUS_M, SoilSample

Some functions are already implemented (marked DONE) as a style reference —
several of them call TODO functions from this file or from agiot_ds.py, so
they'll only behave correctly once those TODOs are correct.
"""

from __future__ import annotations

import math

from app.agiot_ds import AgVector, StrRef, parse_sample_line

EARTH_RADIUS_M = 6_371_000.0


class BudgetInfeasible(Exception):
    """Raised when budget_kg is below the minimum feasible total N for the zones."""


class SoilSample:
    __slots__ = ("lat", "lon", "rate_kg_ha")

    def __init__(self, lat: float, lon: float, rate_kg_ha: float) -> None:
        self.lat = lat
        self.lon = lon
        self.rate_kg_ha = rate_kg_ha


def round_to_half_kg(value: float) -> float:
    # DONE — nearest 0.5; ties at .25/.75 round up.
    return math.floor(value * 2 + 0.5) / 2


def haversine_m(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    # TODO 10
    for lat in (lat1, lat2):
        if not (-90.0 <= lat <= 90.0):
            raise ValueError("latitude out of range")
    for lon in (lon1, lon2):
        if not (-180.0 <= lon <= 180.0):
            raise ValueError("longitude out of range")
    phi1 = math.radians(lat1)
    phi2 = math.radians(lat2)
    d_phi = math.radians(lat2 - lat1)
    d_lambda = math.radians(lon2 - lon1)
    a = (
        math.sin(d_phi / 2.0) ** 2
        + math.cos(phi1) * math.cos(phi2) * math.sin(d_lambda / 2.0) ** 2
    )
    # float error can push a slightly past 1.0, which would make sqrt/asin blow up
    a = min(1.0, max(0.0, a))
    return 2.0 * EARTH_RADIUS_M * math.asin(math.sqrt(a))


def decayed_soil_credit_kg_ha(
    credit_kg_ha: float,
    days_since_sample: int,
    half_life_days: float = 180.0,
) -> float:
    # DONE — exponential half-life decay.
    if credit_kg_ha < 0:
        raise ValueError("credit must be non-negative")
    if days_since_sample < 0:
        raise ValueError("days_since_sample must be non-negative")
    if half_life_days <= 0:
        raise ValueError("half_life_days must be positive")
    return credit_kg_ha * (0.5 ** (days_since_sample / half_life_days))


def idw_weights(
    distances_m: AgVector,
    power: float = 2.0,
    epsilon_m: float = 1.0,
) -> AgVector:
    """Normalized IDW weights in AgVector. Exact distance 0 -> unit weight on that index."""
    # TODO 11: must read distances via .at() / .size(); return AgVector (not list)
    n = distances_m.size()
    if n == 0:
        raise ValueError("distances must not be empty")
    if power <= 0 or epsilon_m <= 0:
        raise ValueError("power and epsilon_m must be positive")

    exact_hit = -1
    for i in range(n):
        d = distances_m.at(i)
        if d < 0:
            raise ValueError("distance must be non-negative")
        if d == 0.0 and exact_hit == -1:
            exact_hit = i

    weights = AgVector(n)
    if exact_hit >= 0:
        for i in range(n):
            weights.push_back(1.0 if i == exact_hit else 0.0)
        return weights

    total = 0.0
    for i in range(n):
        w = 1.0 / (distances_m.at(i) + epsilon_m) ** power
        weights.push_back(w)
        total += w
    for i in range(n):
        ref = weights.at_ref(i)
        ref.set(ref.get() / total)
    return weights


def load_samples_from_buffer(payload: bytearray) -> list[SoilSample]:
    """Parse newline-separated 'lat,lon,rate' lines using StrRef — no str.split on lines.

    DONE — calls your parse_sample_line, so it only works once agiot_ds.py's
    TODOs are correct.
    """
    if not payload:
        return []
    samples: list[SoilSample] = []
    line_start = 0
    for i in range(len(payload)):
        if payload[i] == ord("\n"):
            if i > line_start:
                view = StrRef(payload, line_start, i)
                lat, lon, rate = parse_sample_line(view)
                samples.append(SoilSample(lat, lon, rate))
            line_start = i + 1
    if line_start < len(payload):
        view = StrRef(payload, line_start, len(payload))
        lat, lon, rate = parse_sample_line(view)
        samples.append(SoilSample(lat, lon, rate))
    return samples


def interpolate_rate_kg_ha(
    samples: list[SoilSample],
    target_lat: float,
    target_lon: float,
    power: float = 2.0,
    epsilon_m: float = 1.0,
) -> float:
    """DONE — calls your haversine_m and idw_weights."""
    if not samples:
        raise ValueError("samples must not be empty")
    if not (-90.0 <= target_lat <= 90.0 and -180.0 <= target_lon <= 180.0):
        raise ValueError("target coordinates out of range")
    if power <= 0 or epsilon_m <= 0:
        raise ValueError("power and epsilon_m must be positive")

    distances = AgVector(len(samples))
    rates = AgVector(len(samples))
    for sample in samples:
        if not (-90.0 <= sample.lat <= 90.0 and -180.0 <= sample.lon <= 180.0):
            raise ValueError("sample coordinates out of range")
        if sample.rate_kg_ha < 0:
            raise ValueError("sample rate must be non-negative")
        distances.push_back(haversine_m(target_lat, target_lon, sample.lat, sample.lon))
        rates.push_back(sample.rate_kg_ha)

    weights = idw_weights(distances, power=power, epsilon_m=epsilon_m)
    blended = 0.0
    for i in range(weights.size()):
        blended += weights.at(i) * rates.at(i)
    return round_to_half_kg(blended)


def effective_n_rate_kg_ha(
    target_kg_ha: float,
    soil_n_credit_kg_ha: float,
    days_since_sample: int,
    half_life_days: float = 180.0,
    min_kg_ha: float = 0.0,
    max_kg_ha: float = 200.0,
) -> float:
    # DONE — target minus decayed credit, clamped, rounded.
    if min_kg_ha > max_kg_ha:
        raise ValueError("min_kg_ha must be <= max_kg_ha")
    if target_kg_ha < 0:
        raise ValueError("target must be non-negative")

    credit = decayed_soil_credit_kg_ha(
        soil_n_credit_kg_ha, days_since_sample, half_life_days
    )
    raw = target_kg_ha - credit
    clamped = max(min_kg_ha, min(max_kg_ha, raw))
    return round_to_half_kg(clamped)


def allocate_field_budget(
    zone_rates_kg_ha: AgVector,
    zone_areas_ha: AgVector,
    budget_kg: float,
    min_rate_kg_ha: float = 0.0,
) -> tuple[AgVector, float]:
    """Uniform scale + 0.5 rounding. Mutate via AgRef where helpful. Return AgVector."""
    # TODO 12
    n = zone_rates_kg_ha.size()
    if zone_areas_ha.size() != n:
        raise ValueError("zone rates and areas must have the same length")
    if budget_kg < 0:
        raise ValueError("budget must be non-negative")
    if min_rate_kg_ha < 0:
        raise ValueError("min_rate_kg_ha must be non-negative")
    for i in range(n):
        if zone_rates_kg_ha.at(i) < 0:
            raise ValueError("zone rates must be non-negative")
        if zone_areas_ha.at(i) <= 0:
            raise ValueError("zone areas must be positive")

    def apply_factor(factor: float) -> tuple[AgVector, float, bool]:
        rates = AgVector(max(n, 1))
        total = 0.0
        meets_min = True
        for i in range(n):
            rate = round_to_half_kg(zone_rates_kg_ha.at(i) * factor)
            if rate < min_rate_kg_ha:
                meets_min = False
            rates.push_back(rate)
            total += rate * zone_areas_ha.at(i)
        return rates, total, meets_min

    rates, total, meets_min = apply_factor(1.0)
    if total <= budget_kg:
        if not meets_min:
            # f is capped at 1, so scaling can never raise a rate that already
            # sits below the floor at full rate.
            raise BudgetInfeasible("zone rate below min_rate_kg_ha at full rate")
        return rates, total

    # total(f) is a nondecreasing step function of f (per-zone 0.5 rounding),
    # so a closed-form factor budget/total can overshoot after rounding.
    # Binary search the largest f whose rounded total fits the budget.
    lo, hi = 0.0, 1.0
    for _ in range(100):
        mid = (lo + hi) / 2.0
        _, mid_total, _ = apply_factor(mid)
        if mid_total <= budget_kg:
            lo = mid
        else:
            hi = mid
    rates, total, meets_min = apply_factor(lo)
    if not meets_min or total > budget_kg:
        raise BudgetInfeasible("budget below minimum feasible total for zones")
    return rates, total
