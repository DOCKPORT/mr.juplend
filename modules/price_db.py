"""Price table: the latest USD price per asset, with no history."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from typing import Final

from .report import TokenRow

SCHEMA: Final[str] = """
    CREATE TABLE IF NOT EXISTS Prices (
        symbol TEXT PRIMARY KEY,
        mint TEXT NOT NULL,
        usd_price REAL NOT NULL,
        fetched_at TEXT NOT NULL
    )
"""

DELETE_SQL: Final[str] = "DELETE FROM Prices"

UPSERT_SQL: Final[str] = """
    INSERT INTO Prices (symbol, mint, usd_price, fetched_at)
    VALUES (?, ?, ?, ?)
    ON CONFLICT(symbol) DO UPDATE SET
        mint = excluded.mint,
        usd_price = excluded.usd_price,
        fetched_at = excluded.fetched_at
"""


def price_values(
    rows: Sequence[TokenRow],
    prices: Mapping[str, float],
    fetched_at: str,
) -> list[tuple[str, str, float, str]]:
    """Return one Prices row per token that has a mint and a price."""
    values: list[tuple[str, str, float, str]] = []
    for row in rows:
        price = prices.get(row.mint)
        if not row.mint or price is None:
            continue
        values.append((row.symbol, row.mint, price, fetched_at))
    return values
