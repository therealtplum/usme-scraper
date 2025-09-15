
from __future__ import annotations

import re
from typing import Dict, List, Optional

from bs4 import BeautifulSoup


def parse_index(html: str) -> List[Dict[str, Optional[float]]]:
    """Parse a USME index page (text-only strategy for resilience)."""
    soup = BeautifulSoup(html, "lxml")
    text = soup.get_text("\n", strip=True)
    chunks = re.split(r'(?:^|\n)\s*Listing ID\s*(?=\n)', text, flags=re.I)
    rows = []
    for ch in chunks[1:]:
        seg = re.sub(r"[ \t]+", " ", ch.strip())
        m_id = re.search(r"^(\d{5,})\b", seg)
        if not m_id:
            continue
        listing_id = m_id.group(1)

        def grab(label: str, pat: str = r"([^\n]+)") -> Optional[str]:
            m = re.search(rf"{label}\s*{pat}", seg, flags=re.I)
            return m.group(1).strip() if m else None

        location = grab(r"Location")
        state, county = None, None
        if location:
            m_loc = re.search(r"([A-Za-z ]+),\s*([A-Z]{2})", location)
            if m_loc:
                county = m_loc.group(1).strip()
                state = m_loc.group(2).strip()

        acres_raw = grab(r"Net Mineral Acres")
        cf_raw = grab(r"Average Monthly Net Cash Flow|Avg Monthly Net Cash Flow")

        def to_float(x: Optional[str]) -> Optional[float]:
            if not x:
                return None
            m = re.search(r"[\d.]+", x.replace(",", ""))
            return float(m.group()) if m else None

        net_acres = to_float(acres_raw)
        monthly_cf = to_float(cf_raw)

        rows.append({
            "listing_id": listing_id,
            "state": state,
            "county": county,
            "net_acres": net_acres,
            "avg_monthly_net_cash_flow": monthly_cf,
        })
    return rows
