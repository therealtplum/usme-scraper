
from __future__ import annotations

DEFAULT_HEADERS = {"User-Agent": "USMEAnalyzer/0.1 (+contact@example.com)"}
INDEX_URL = "https://www.usmineralexchange.com/mineral-listings"

STATE_TAX = {
    "TX": 0.06, "NM": 0.09, "OK": 0.07, "ND": 0.10, "LA": 0.09,
    "CO": 0.07, "UT": 0.07,
}

NMA_DEFAULTS = {
    "TX": (3000, 10000),
    "NM": (2000, 7000),
    "OK": (1500, 6000),
    "LA": (1500, 6000),
    "CO": (1500, 6000),
    "UT": (1000, 4000),
}

CF_MULT_LOW = 36.0
CF_MULT_HIGH = 72.0

PERSONAL_TAX = 0.30
DEPLETION = 0.15

WTI_CURRENT = 75.0
WTI_BASELINE = 75.0
OIL_ELASTICITY = 0.80

HH_CURRENT = 2.75
HH_BASELINE = 2.75
GAS_ELASTICITY = 0.60

DEFAULT_OIL_PCT = 0.65
DEFAULT_GAS_PCT = 0.35

RETRYABLE = {429, 500, 502, 503, 504}
