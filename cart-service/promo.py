"""Promo codes for the metal music store checkout (issue #4).

Design notes
------------
Promo codes are pure data here so the 10% math and the rejection branches can
be unit tested without any Flask or network layer. All public money helpers
return plain floats rounded to 2 decimals (currency) and use
:func:`subtotal_of` so line items and the endpoint agree on the arithmetic.

Active codes
------------
``METAL10``  10% off the cart subtotal
``HEADBANGER5``  $5.00 off (flat) - secondary example of a *valid* code

Rejected codes
--------------
Any unknown string, an empty code, and the ``EXPIRED1`` fixture, which is
expired and therefore never applies a discount.
"""

from __future__ import annotations

import datetime as _dt
from typing import Any, Callable

MONEY = 2


class CartError(Exception):
    """Raised when a cart session or promo input is unusable."""


# ---------------------------------------------------------------------------
# Promo registry
# ---------------------------------------------------------------------------

# Each promo: description, an expiry (``None`` = never expires) and a function
# mapping subtotal -> discount amount. Kept as data so tests can iterate them.
PROMOCODES: dict[str, dict[str, Any]] = {
    "METAL10": {
        "description": "10% off your order",
        "percent_off": 0.10,
        "expires": None,
        "active": True,
    },
    "HEADBANGER5": {
        "description": "$5 off your order",
        "flat_off": 5.00,
        "expires": None,
        "active": True,
    },
    # Explicitly expired fixture used by the acceptance criteria. It must never
    # apply a discount, so it is rejected with reason "expired".
    "EXPIRED1": {
        "description": "Expired spring promo",
        "percent_off": 0.10,
        "expires": _dt.datetime(2020, 1, 1, tzinfo=_dt.timezone.utc),
        "active": True,
    },
    # Known but disabled code, rejected with reason "inactive".
    "BLACKSABB4LIFE": {
        "description": "Retired loyalty promo",
        "percent_off": 0.15,
        "expires": None,
        "active": False,
    },
}


def _money(value: float) -> float:
    """Round to 2 decimal currency and return a plain ``float``."""
    return round(float(value) + 0.0, MONEY)


# ---------------------------------------------------------------------------
# Cart helpers
# ---------------------------------------------------------------------------


def subtotal_of(cart: list[dict] | None) -> float:
    """Cart subtotal = sum(line price * qty), rounded to 2 decimals."""
    if not cart:
        return 0.0
    total = 0.0
    for line in cart:
        total += float(line.get("price", 0.0)) * int(line.get("qty", 1))
    return _money(total)


def get_session(session_id: str, carts: dict[str, list[dict]] | None = None) -> list[dict]:
    """Return the cart for ``session_id`` or raise :class:`CartError`."""
    if not session_id:
        raise CartError("session_id is required")

    store = carts if carts is not None else _default_carts()
    if session_id not in store:
        raise CartError(f"unknown session: {session_id}")
    return store[session_id]


# ---------------------------------------------------------------------------
# Promo logic
# ---------------------------------------------------------------------------


def validate_code(code: str | None) -> tuple[bool, str]:
    """Return ``(ok, reason)`` for ``code``.

    ``reason`` is one of ``"ok"``, ``"invalid"``, ``"expired"``, ``"inactive"``
    or ``"missing"``. Anything that is not an exact, active, unexpired promo
    code must come back not-ok: unknown codes, empty/None codes, retired
    codes and expired codes such as ``EXPIRED1``.
    """
    if code is None or str(code).strip() == "":
        return False, "missing"

    key = str(code).strip().upper()

    if key not in PROMOCODES:
        return False, "invalid"

    promo = PROMOCODES[key]

    if promo.get("expires") is not None and promo["expires"] <= _dt.datetime.now(_dt.timezone.utc):
        return False, "expired"

    if not promo.get("active", True):
        return False, "inactive"

    return True, "ok"


def discount_amount(code: str | None, subtotal: float) -> float:
    """Compute the discount that ``code`` yields on ``subtotal``.

    Any non-valid code yields ``0.0``. Metaballs included: the discount can
    never exceed the subtotal, so the total is never negative.
    """
    ok, _ = validate_code(code)
    if not ok:
        return 0.0

    promo = PROMOCODES[str(code).strip().upper()]
    subtotal = _money(subtotal)

    if "percent_off" in promo:
        raw = subtotal * float(promo["percent_off"])
    elif "flat_off" in promo:
        raw = float(promo["flat_off"])
    else:  # pragma: no cover - defensive, all seeded promos configure
        return 0.0

    return _money(min(max(raw, 0.0), subtotal))


def apply_promo(code: str | None, subtotal: float) -> dict:
    """Build the response payload for a promo quote.

    Always returns the five keys the endpoint contract requires::

        {"subtotal": float, "discount": float, "total": float,
         "code": str | None, "valid": bool, "reason": str}
    """
    subtotal = _money(subtotal)
    ok, reason = validate_code(code)

    discount = discount_amount(code, subtotal) if ok else 0.0
    total = _money(subtotal - discount)

    code_out = str(code).strip().upper() if ok else (str(code).strip().upper() if code else None)

    return {
        "subtotal": subtotal,
        "discount": discount,
        "total": total,
        "code": code_out if ok else None,
        "valid": bool(ok),
        "reason": reason,
    }


# ---------------------------------------------------------------------------
# Session store indirection (module-level for testability)
# ---------------------------------------------------------------------------

_CARTS: dict[str, list[dict]] = {}


def _default_carts() -> dict[str, list[dict]]:
    return _CARTS


def add_to_cart(session_id: str, name: str, price: float, qty: int = 1, carts: dict[str, list[dict]] | None = None) -> list[dict]:
    """Add a line item and return the cart. Exposed for tests/callers."""
    store = carts if carts is not None else _default_carts()
    cart = store.setdefault(session_id, []) if session_id else []

    for line in cart:
        if line["name"] == name:
            line["qty"] += int(qty)
            return cart

    cart.append({"name": name, "price": float(price), "qty": int(qty)})
    return cart


# ---------------------------------------------------------------------------
# Helpers for tests / callers
# ---------------------------------------------------------------------------


def promo_codes() -> list[str]:
    """All promo codes in the catalog, lower-cased for callers that show them."""
    return sorted(code.lower() for code in PROMOCODES)


def active_codes() -> list[str]:
    """Codes that currently validate against an empty subtotal."""
    return [code for code in PROMOCODES if validate_code(code)[0]]


# Convenience aliases mirroring how the app wires the helpers
add_item = add_to_cart
money = _money

__all__ = [
    "CartError",
    "PROMOCODES",
    "apply_promo",
    "discount_amount",
    "get_session",
    "subtotal_of",
    "validate_code",
]
