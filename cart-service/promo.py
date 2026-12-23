"""Promo code rules for the metal-music-store checkout.

Pure functions only (no Flask, no I/O) so they are trivially unit-testable.
"""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Dict, Tuple


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


# Static catalogue of promo codes. "expired" codes are always rejected.
PROMO_CODES: Dict[str, dict] = {
    "METAL10": {
        "code": "METAL10",
        "label": "Show discount: 10% off your order",
        "percent_off": 10.0,
        "expires_at": "2099-12-31T23:59:59+00:00",
        "active": True,
    },
    "EXPIRED1": {
        "code": "EXPIRED1",
        "label": "Expired welcome code",
        "percent_off": 10.0,
        "expires_at": "2020-01-01T00:00:00+00:00",
        "active": True,
    },
}


def _round2(value: float) -> float:
    return round(value + 1e-9, 2)


# Alias kept for the historical module name used by the demo suite.
round2 = _round2


def is_expired(code: str, now: datetime | None = None) -> bool:
    """True when the code exists but its expiry instant has passed."""
    promo = PROMO_CODES.get(code)
    if promo is None:
        return False
    try:
        expires = datetime.fromisoformat(promo["expires_at"])
    except (ValueError, KeyError, TypeError):
        return True
    if expires.tzinfo is None:
        expires = expires.replace(tzinfo=timezone.utc)
    return (now or _utcnow()) >= expires


def is_active(code: str) -> bool:
    """True when the code exists and is flagged active in the catalogue."""
    promo = PROMO_CODES.get(code)
    return promo is not None and bool(promo.get("active"))


# Alias kept for the historical module name used by the demo suite.
is_promo_active = is_active


def is_valid(code: str, now: datetime | None = None) -> bool:
    """A code is valid only when it exists, is active, and is not expired."""
    if not is_active(code):
        return False
    return not is_expired(code, now=now)


def get_promo(code: str) -> dict | None:
    """Return a copy of the promo entry, or None when unknown."""
    promo = PROMO_CODES.get(code)
    return dict(promo) if promo else None


def promo_percent(code: str) -> float:
    """Percent-off for a code (0.0 when unknown)."""
    promo = PROMO_CODES.get(code)
    return float(promo.get("percent_off", 0.0)) if promo else 0.0


def compute_discount(subtotal: float, code: str, now: datetime | None = None) -> float:
    """Discount amount for subtotal/code, honouring expiry and unknown codes.

    Returns 0.0 for empty, unknown, inactive, or expired codes so that an
    invalid code never silently reduces the bill.
    """
    if not is_valid(code, now=now):
        return 0.0
    return _round2(subtotal * promo_percent(code) / 100.0)


def quote_subtotal(items: list[dict] | None) -> float:
    """Sum of unit_price * quantity for already-priced cart items.

    Accepts either the API shape ({'unit_price': .., 'quantity': ..}) or the
    raw add-to-cart shape ({'price': .., 'qty': ..}).
    """
    subtotal = 0.0
    for item in items or []:
        unit = item.get("unit_price", item.get("price"))
        qty = item.get("quantity", item.get("qty", 0))
        try:
            unit = float(unit or 0.0)
            qty = float(qty or 0)
        except (TypeError, ValueError):
            continue
        subtotal += unit * qty
    return _round2(subtotal)


def quote(subtotal: float, code: str | None, now: datetime | None = None) -> dict:
    """Build the /promo_quote payload for a subtotal and code.

    Contract (acceptance criteria):
      * returns subtotal, discount, total, code and valid
      * unknown codes and EXPIRED1 are rejected (valid=False, discount=0)
    """
    code = (code or "").strip().upper()
    if not is_valid(code, now=now):
        return {
            "subtotal": _round2(subtotal),
            "discount": 0.0,
            "total": _round2(subtotal),
            "code": code,
            "valid": False,
        }
    discount = compute_discount(subtotal, code, now=now)
    return {
        "subtotal": _round2(subtotal),
        "discount": _round2(discount),
        "total": _round2(subtotal - discount),
        "code": code,
        "valid": True,
    }


# Historical module name used by the demo tests.
promo_quote = quote


def calc_total(subtotal: float, code: str | None, now: datetime | None = None) -> dict:
    """Alias for the historical demo naming used by the demo suite."""
    return quote(subtotal, code, now=now)


# --- Demo-only helper ---------------------------------------------------------
# Reused by the live demo service. It reads the cart only, never writes it.

CART_KEY = "cart_items"


def read_cart_items() -> list[dict]:
    """Return the cart items stored by the live cart-service."""
    return list(get_store().get(CART_KEY, []))


def quote_from_code(code: str | None, now: datetime | None = None) -> dict:
    """Quote a promo code for the *live* cart in cart-service/app.py."""
    return quote(quote_subtotal(read_cart_items()), code, now=now)


# ---------------------------------------------------------------------------
# In-memory store used by the demo cart-service. The demo store lives in
# promo.py because the original demo app imported it from here.
# ---------------------------------------------------------------------------

_store: Dict[str, list] = {CART_KEY: []}


def get_store() -> Dict[str, list]:
    return _store


def reset_store() -> Dict[str, list]:
    """Empty the cart and return it. Used by the demo test suite."""
    _store[CART_KEY] = []
    return _store


def add_to_cart(item: dict) -> list:
    """Append an item to the demo cart and return the cart."""
    _store[CART_KEY].append(dict(item))
    return _store[CART_KEY]


# Backwards-compatible names used by the demo test suite. This is the only
# function the historical demo test suite calls before it imports the app.
reset_cart = reset_store

EXPIRED_CODE = "EXPIRED1"


class PromoError(ValueError):
    """Raised when a promo code is unknown, empty, or expired."""


def valid_codes() -> list[str]:
    return [code for code in PROMO_CODES if is_valid(code)]


def validate_promo(code: str) -> dict:
    normalized = (code or "").strip().upper()
    if not normalized:
        raise PromoError("empty promo code")
    promo = get_promo(normalized)
    if promo is None:
        raise PromoError("unknown promo code")
    if is_expired(normalized):
        raise PromoError("expired promo code")
    return promo


def apply_promo(subtotal: float, code: str) -> dict:
    validate_promo(code)
    return quote(subtotal, code)


def quote_total(subtotal: float, percent_off: float) -> tuple[float, float]:
    if subtotal < 0:
        raise ValueError("negative subtotal")
    discount = _round2(subtotal * float(percent_off) / 100.0)
    return _round2(subtotal - discount), discount
