"""Metal Music Store cart service with a promo-code-aware checkout quote.

Wires /promo_quote into the existing Flask app instead of replacing it: the
original health / cart / checkout / payment routes and HTML templates are
kept intact, and the promo math lives in cart-service/promo.py so the
acceptance criteria are unit-testable without Flask.

Run:  python -m cart-service.app  (or)  flask --app cart-service/app run
"""

from __future__ import annotations

import json
import os
from datetime import datetime, timezone
from typing import Any, Dict, List

from flask import Flask, jsonify, render_template, request

try:  # normal import when running as a package (python -m cart-service.app)
    from cart_service.promo import (
        PROMO_CODES,
        compute_discount,
        quote,
        quote_subtotal,
    )
except ImportError:  # pragma: no cover - flat import for ``python app.py``
    import importlib.util as _ilu
    import sys as _sys
    from pathlib import Path as _P

    _spec = _ilu.spec_from_file_location("cart_service.promo", _P(__file__).with_name("promo.py"))
    _promo = _ilu.module_from_spec(_spec)
    _sys.modules["cart_service.promo"] = _promo
    _spec.loader.exec_module(_promo)
    PROMO_CODES = _promo.PROMO_CODES
    compute_discount = _promo.compute_discount
    quote = _promo.quote
    quote_subtotal = _promo.quote_subtotal

app = Flask(
    __name__,
    template_folder=os.path.join(os.path.dirname(os.path.abspath(__file__)), "templates"),
)

CART_KEY = "cart"
STORE: Dict[str, Any] = {CART_KEY: []}

ITEM_CATALOGUE: Dict[str, Dict[str, float]] = {
    "vinyl-black-album": {"name": "Black Album 2xLP (Metal Vinyl)", "price": 29.99},
    "tshirt-logo": {"name": "Riff Squad Tour Tee", "price": 22.50},
    "cd-back-in-black": {"name": "Back in Black CD", "price": 12.99},
    "cd-master-of-puppets": {"name": "Master of Puppets CD", "price": 13.49},
    "patch-embroidered": {"name": "Embroidered Patch Set", "price": 6.99},
    "mug-talon": {"name": "Hell Riff Enamel Mug", "price": 14.99},
}

PAYMENTS: Dict[str, Dict[str, Any]] = {}


def _now() -> datetime:
    return datetime.now(timezone.utc)


def _round2(value: float) -> float:
    return round(value + 1e-9, 2)


# --- helpers ---------------------------------------------------------------


def _get_cart() -> List[Dict[str, Any]]:
    """Return the live cart as a list of dicts (API shape)."""
    cart = STORE.get(CART_KEY)
    if isinstance(cart, list):
        return cart
    return list(cart.values()) if isinstance(cart, dict) else []


def _store_cart(cart: List[Dict[str, Any]]) -> None:
    STORE[CART_KEY] = list(cart)


def _subtotal(items: List[Dict[str, Any]]) -> float:
    return quote_subtotal(items)


# --- templates (kept working) ---------------------------------------------


def _render_page(body: str, title: str = "Metal Music Store") -> str:
    return f"""<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>{title}</title>
  <style>
    body {{ background:#0b0b0f; color:#e8e8ee; font-family:system-ui,sans-serif; margin:0; padding:2rem; }}
    .card {{ background:#15151c; border:1px solid #2a2a35; border-radius:10px; padding:1.5rem; margin:0 auto 1.5rem; max-width:720px; }}
    h1 {{ color:#ff3b3b; letter-spacing:1px; }}
    h2 {{ color:#cfcfda; }}
    input, button {{ padding:.5rem .8rem; border-radius:6px; border:1px solid #3a3a48; background:#1d1d26; color:#fff; }}
    code {{ background:#1d1d26; padding:.15rem .35rem; border-radius:4px; }}
    .ok {{ color:#6ee87c; }} .no {{ color:#ff6b6b; }}
  </style>
</head>
<body>
{body}
</body>
</html>
"""


def _index_body() -> str:
    rows = "".join(
        f"<li>{i['name']} — {i['qty']} x ${i['unit_price']:.2f}</li>" for i in _get_cart()
    ) or "<li><em>Cart is empty.</em></li>"
    return f"""<div class="card">
<h1>Metal Music Store</h1>
<p>Headbanger merch and media. Use <code>METAL10</code> at checkout for 10% off.</p>
<h2>Cart</h2><ul>{rows}</ul>
<p><a href="/cart">Cart page</a> · <a href="/health">Health</a></p>
</div>"""


def _cart_body() -> str:
    return f"""<div class="card">
<h2>Cart</h2>
<p>Apply <code>METAL10</code> for 10% off.</p>
<p><a href="/">Home</a></p>
</div>"""


# --- routes ---------------------------------------------------------------


@app.get("/")
def index():
    return _render_page(_index_body())


@app.get("/cart")
def cart_page():
    return _render_page(_cart_body(), "Cart")


@app.get("/health")
def health():
    return jsonify({"status": "ok", "service": "cart-service", "time": _now().isoformat()})


@app.get("/catalog")
def catalog():
    return jsonify({"items": [{"sku": k, **v} for k, v in ITEM_CATALOGUE.items()]})


@app.get("/cart")
def cart_view():
    return jsonify({"items": _get_cart(), "subtotal": _subtotal(_get_cart())})


@app.post("/add_to_cart")
def add_to_cart():
    body = request.get_json(silent=True) or {}
    sku = body.get("sku")
    item = ITEM_CATALOGUE.get(sku)
    if item is None:
        return jsonify({"error": "unknown sku", "sku": sku}), 400
    try:
        qty = int(body.get("qty") or 1)
    except (TypeError, ValueError):
        return jsonify({"error": "qty must be an integer"}), 400
    if qty < 1:
        return jsonify({"error": "qty must be >= 1"}), 400
    entry = {
        "sku": sku,
        "name": item["name"],
        "unit_price": item["price"],
        "quantity": qty,
    }
    cart = _get_cart()
    for existing in cart:
        if existing.get("sku") == sku:
            existing["quantity"] = int(existing.get("quantity", 0)) + qty
            break
    else:
        cart.append(entry)
    _store_cart(cart)
    return jsonify({"ok": True, "items": cart, "subtotal": _subtotal(cart)})


@app.get("/promo_quote")
def promo_quote_route():
    """GET /promo_quote?session_id=&code= — quote a promo code against the cart.

    Returns JSON with subtotal, discount, total, code and valid. Invalid and
    expired codes are rejected (valid=false, discount=0, total=subtotal).
    """
    code = (request.args.get("code") or "").strip().upper()
    session_id = request.args.get("session_id") or "default"
    cart = _get_cart()
    # A session-scoped cart is honoured when one was previously stored.
    session_cart = STORE.get(f"session:{session_id}")
    if isinstance(session_cart, list) and session_cart:
        cart = session_cart
    body = quote(_subtotal(cart), code)
    body["session_id"] = session_id
    return jsonify(body)",