"""Promo code logic for the cart service.

This module is kept separate so it can be unit-tested and reused by the
checkout service without importing HTTP server details.
"""

from __future__ import annotations

from dataclasses import dataclass

EXPIRED_CODE = "EXPIRED1"


@dataclass(frozen=True)
class Promo:
    code: str
    percent_off: float
    description: str
    active: bool = True


#: In-memory catalog. In production this would be a signed, time-aware store.
PROMOS: dict[str, Promo] = {
    "METAL10": Promo(
        code="METAL10",
        percent_off=10.0,
        description="10% off checkout subtotal",
        active=True,
    ),
    "EXPIRED1": Promo(
        code="EXPIRED1",
        percent_off=15.0,
        description="Expired promotional code",
        active=False,
    ),
}


class PromoError(ValueError):
    """Raised when a promo code is invalid or expired."""


def valid_codes() -> list[str]:
    """Return the active promo codes (for debugging/tests)."""
    return [code for code, promo in PROMOS.items() if promo.active]


def get_promo(code: str) -> Promo:
    """Look up a promo code; raise PromoError for unknown codes."""
    normalized = (code or "").strip().upper()
    if not normalized:
        raise PromoError("Promo code is required")
    promo = PROMOS.get(normalized)
    if promo is None:
        raise PromoError(f"Invalid promo code: {normalized}")
    return promo


def validate_promo(code: str) -> dict:
    """Return promo metadata or raise PromoError for invalid/expired codes."""
    promo = get_promo(code)
    if not promo.active:
        raise PromoError(f"Promo code has expired: {promo.code}")
    return {
        "code": promo.code,
        "percent_off": promo.percent_off,
        "description": promo.description,
    }


def quote_total(subtotal: float, percent_off: float) -> tuple[float, float]:
    """Return (total, discount) for a subtotal and percent-off percentage."""
    if subtotal < 0:
        raise ValueError("Subtotal cannot be negative")
    discount = round(subtotal * (percent_off / 100.0), 2)
    total = round(subtotal - discount, 2)
    return total, discount


def apply_promo(subtotal: float, code: str) -> dict:
    """Validate a promo and compute its quote in one call."""
    promo = validate_promo(code)
    total, discount = quote_total(subtotal, promo["percent_off"])
    return {
        "code": promo["code"],
        "valid": True,
        "subtotal": round(float(subtotal), 2),
        "discount": discount,
        "total": total,
    }
