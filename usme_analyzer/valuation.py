
from __future__ import annotations

from typing import Optional, Tuple

from .constants import (
    CF_MULT_HIGH,
    CF_MULT_LOW,
    DEPLETION,
    DEFAULT_GAS_PCT,
    DEFAULT_OIL_PCT,
    GAS_ELASTICITY,
    HH_BASELINE,
    HH_CURRENT,
    NMA_DEFAULTS,
    PERSONAL_TAX,
    STATE_TAX,
    OIL_ELASTICITY,
    WTI_BASELINE,
    WTI_CURRENT,
)


def commodity_multiplier(oil_pct: Optional[float] = DEFAULT_OIL_PCT, gas_pct: Optional[float] = DEFAULT_GAS_PCT) -> float:
    oil_factor = (WTI_CURRENT / max(WTI_BASELINE, 1e-9)) ** OIL_ELASTICITY
    gas_factor = (HH_CURRENT / max(HH_BASELINE, 1e-9)) ** GAS_ELASTICITY
    oil_share = DEFAULT_OIL_PCT if oil_pct is None else oil_pct
    gas_share = DEFAULT_GAS_PCT if gas_pct is None else gas_pct
    return oil_share * oil_factor + gas_share * gas_factor


def after_tax_annual_cf(
    annual_gross: Optional[float], state_code: Optional[str], personal_tax: float = PERSONAL_TAX, depletion: float = DEPLETION
) -> Optional[float]:
    if annual_gross is None:
        return None
    state_load = STATE_TAX.get(state_code or "", 0.08)
    net_after_state = annual_gross * (1 - state_load)
    personal = personal_tax * net_after_state * (1 - depletion)
    return net_after_state - personal


def fv_cf_range(
    annual_gross: Optional[float], state_code: Optional[str], mult_low: float = CF_MULT_LOW, mult_high: float = CF_MULT_HIGH
) -> tuple[Optional[float], Optional[float]]:
    if annual_gross is None:
        return (None, None)
    state_load = STATE_TAX.get(state_code or "", 0.08)
    net_after_state = annual_gross * (1 - state_load)
    return (net_after_state * mult_low, net_after_state * mult_high)


def fv_nma_range(nma: Optional[float], state_code: Optional[str]) -> tuple[Optional[float], Optional[float]]:
    if nma is None:
        return (None, None)
    lo, hi = NMA_DEFAULTS.get(state_code or "", (2000, 7000))
    return (nma * lo, nma * hi)


def blended_fair_value(v1_low: Optional[float], v1_high: Optional[float], v2_low: Optional[float], v2_high: Optional[float]) -> Optional[float]:
    mids = []
    if v1_low is not None and v1_high is not None:
        mids.append((v1_low + v1_high) / 2.0)
    if v2_low is not None and v2_high is not None:
        mids.append((v2_low + v2_high) / 2.0)
    return None if not mids else sum(mids) / len(mids)
