
from __future__ import annotations

import random
import time
import requests

from .constants import DEFAULT_HEADERS, INDEX_URL, RETRYABLE


def fetch_index(page: int = 1, *, timeout: float = 30.0, retries: int = 5, base_sleep: float = 1.5) -> str:
    """Fetch a listing index page with retry & jitter backoff."""
    params = {} if page == 1 else {"page": page}
    attempt = 0
    while True:
        attempt += 1
        try:
            r = requests.get(INDEX_URL, headers=DEFAULT_HEADERS, params=params, timeout=timeout)
            if r.status_code in RETRYABLE:
                raise requests.HTTPError(f"{r.status_code} retryable", response=r)
            r.raise_for_status()
            return r.text
        except requests.RequestException:
            if attempt > retries:
                raise
            sleep = base_sleep * (2 ** (attempt - 1)) + random.uniform(0, 0.5)
            time.sleep(sleep)
