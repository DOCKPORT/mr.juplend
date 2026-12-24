#!/usr/bin/env python3
"""Jupiter Lend API access."""  # noqa: EXE001

from __future__ import annotations

import os
import sys
import time
from collections.abc import Sequence
from typing import Any, Final

import requests

API_URL: Final[str] = "https://api.jup.ag/lend/v1/earn/tokens"
BORROW_URL: Final[str] = "https://api.jup.ag/lend/v1/borrow/vaults"
PRICE_URL: Final[str] = "https://api.jup.ag/price/v3"
PRICE_BATCH_SIZE: Final[int] = 50
TIMEOUT_SECONDS: Final[float] = 15.0

# The API documents supplyRate, rewardsRate, and totalRate in 1e4 scale.
# Live check: USDC supplyRate "380" equals 3.80% APR.
RATE_SCALE: Final[float] = 10_000.0

# Transient status codes. A retry is safe because every call is a GET.
RETRY_STATUS: Final[frozenset[int]] = frozenset({429, 502, 503, 504})
MAX_RETRIES: Final[int] = 2
RETRY_BASE_SECONDS: Final[float] = 1.0
RETRY_MAX_SECONDS: Final[float] = 10.0


class ApiError(RuntimeError):
    """Raised when the API request or response is invalid."""


def read_api_key() -> str:
    """Return the API key from the environment or from jupdev_key.py."""
    env_key = os.getenv("JUP_API_KEY", "").strip()
    if env_key:
        return env_key

    try:
        from .jupdev_key import JUP_API_KEY as local_key
    except ImportError as error:
        raise ApiError(
            "API key not configured. Set JUP_API_KEY or create modules/jupdev_key.py."
        ) from error

    api_key = str(local_key).strip()
    if not api_key:
        raise ApiError("jupdev_key.py does not set JUP_API_KEY.")
    return api_key


def retry_delay(response: requests.Response, attempt: int) -> float:
    """Return the pause before the next try, capped for scheduled jobs."""
    header = response.headers.get("Retry-After", "").strip()
    if header.isdigit():
        return min(float(header), RETRY_MAX_SECONDS)
    return min(RETRY_BASE_SECONDS * (2**attempt), RETRY_MAX_SECONDS)


def request_json(api_key: str, url: str) -> Any:
    """Return the decoded JSON payload from one Jupiter endpoint."""
    headers = {"x-api-key": api_key, "Accept": "application/json"}
    for attempt in range(MAX_RETRIES + 1):
        try:
            response = requests.get(
                url, headers=headers, timeout=TIMEOUT_SECONDS
            )
        except requests.Timeout as error:
            raise ApiError(
                "Request timed out. Check the network and try again."
            ) from error
        except requests.RequestException as error:
            raise ApiError(f"Request failed: {error}") from error

        if response.status_code in RETRY_STATUS and attempt < MAX_RETRIES:
            delay = retry_delay(response, attempt)
            print(
                f"Retry {attempt + 1}/{MAX_RETRIES} after status "
                f"{response.status_code} in {delay:.0f}s.",
                file=sys.stderr,
            )
            time.sleep(delay)
            continue
        break

    if response.status_code == 401:
        raise ApiError("Unauthorized. The API key is missing or invalid.")
    if response.status_code == 429:
        raise ApiError("Rate limit reached. Wait and try again.")
    if response.status_code != 200:
        raise ApiError(
            f"API returned status {response.status_code}: {response.text[:200]}"
        )

    try:
        return response.json()
    except ValueError as error:
        raise ApiError("API response is not valid JSON.") from error


def fetch_json(api_key: str, url: str) -> list[dict[str, Any]]:
    """Return a JSON list from a Jupiter Lend endpoint."""
    payload = request_json(api_key, url)
    if not isinstance(payload, list):
        raise ApiError(f"Unexpected response shape: {type(payload).__name__}")
    return [item for item in payload if isinstance(item, dict)]


def fetch_tokens(api_key: str) -> list[dict[str, Any]]:
    """Return the list of Earn tokens."""
    return fetch_json(api_key, API_URL)


def fetch_vaults(api_key: str) -> list[dict[str, Any]]:
    """Return the list of borrow vaults."""
    return fetch_json(api_key, BORROW_URL)


def parse_usd_price(entry: Any) -> float | None:
    """Return the USD price from one Price API entry, or None."""
    if not isinstance(entry, dict):
        return None
    try:
        price = float(entry.get("usdPrice"))
    except (TypeError, ValueError):
        return None
    return price if price > 0.0 else None


def fetch_prices(api_key: str, mints: Sequence[str]) -> dict[str, float]:
    """Return the current USD price by mint address.

    The Price API omits tokens that have no reliable price. Those mints
    are absent from the result. Mints are sent in batches of 50.
    """
    unique_mints = [mint for mint in dict.fromkeys(mints) if mint]
    prices: dict[str, float] = {}
    for start in range(0, len(unique_mints), PRICE_BATCH_SIZE):
        batch = unique_mints[start : start + PRICE_BATCH_SIZE]
        url = f"{PRICE_URL}?ids={','.join(batch)}"
        payload = request_json(api_key, url)
        if not isinstance(payload, dict):
            raise ApiError(
                f"Unexpected response shape: {type(payload).__name__}"
            )
        for mint in batch:
            price = parse_usd_price(payload.get(mint))
            if price is not None:
                prices[mint] = price
    return prices
