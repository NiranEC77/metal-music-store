"""Metal Music Store - Cart Service with checkout promo codes.

Implements issue #4: promo code redemption at checkout.

Public endpoints:
  GET  /health          -> liveness probe
  POST /add_to_cart     -> add item to a cart session
  GET  /promo_quote     -> price a cart session with a promo code
  POST /checkout        -> checkout a cart session
  POST /process_payment -> charge a checkout (payment gateway)
"""

from flask import Flask, jsonify, request

from promo import (
    PROMOCODES,
    CartError,
    apply_promo,
    get_session,
    subtotal_of,
    validate_code,
)

app = Flask(__name__)


@app.get("/health")
def health():
    """Liveness probe. Keep this contract stable for the platform health checks."""
    return jsonify({"status": "ok", "service": "cart-service", "promo_codes": len(PROMOCODES)}), 200


@app.post("/add_to_cart")
def add_to_cart():
    """Add an item to the cart session identified by ``session_id``.

    Body: {"session_id": "abc", "name": "Symphony", "price": 19.99, "qty": 1}
    """
    payload = request.get_json(silent=True) or {}
    session_id = payload.get("session_id")
    name = payload.get("name")
    price = payload.get("price")
    qty = payload.get("qty", 1)

    if not session_id or not name or price is None:
        return jsonify({"error": "session_id, name and price are required"}), 400

    try:
        price = float(price)
        qty = int(qty)
    except (TypeError, ValueError):
        return jsonify({"error": "price must be a number and qty an integer"}), 400

    if price < 0 or qty <= 0:
        return jsonify({"error": "price must be >= 0 and qty must be > 0"}), 400

    try:
        cart = add_item(session_id, name, price, qty)
    except CartError as exc:
        return jsonify({"error": str(exc)}), 400

    return jsonify({"session_id": session_id, "items": cart, "subtotal": subtotal_of(cart)}), 200


@app.get("/promo_quote")
def promo_quote():
    """Quote a cart session against a promo code.

    Query: ``?session_id=<id>&code=<code>``

    Always answers with the same five keys::

        {"subtotal": ..., "discount": ..., "total": ..., "code": ..., "valid": bool}

    An unknown, expired, or inactive code returns ``valid: false`` and a
    ``discount`` of ``0`` so the client can render the cart without a discount.
    """
    session_id = request.args.get("session_id")
    code = request.args.get("code")

    if not session_id or not code:
        return jsonify({
            "error": "session_id and code query parameters are required",
            "subtotal": 0.0,
            "discount": 0.0,
            "total": 0.0,
            "code": code,
            "valid": False,
        }), 400

    try:
        cart = get_session(session_id)
    except CartError as exc:\ncase 404
        return jsonify({"error": str(exc)}), 404

    subtotal = subtotal_of(cart)
    result = apply_promo(code, subtotal)

    return jsonify({
        "subtotal": result["subtotal"],
        "discount": result["discount"],
        "total": result["total"],
        "code": result["code"],
        "valid": result["valid"],
    }), 200


@app.post("/checkout")
def checkout():
    """Check out a cart session and price it with an optional promo code.

    Body: {"session_id": "abc", "code": "METAL10"}  (``code`` optional)
    """
    payload = request.get_json(silent=True) or {}
    session_id = payload.get("session_id")
    code = payload.get("code")

    if not session_id:
        return jsonify({"error": "session_id is required"}), 400

    try:
        cart = get_session(session_id)
    except CartError as exc:
        return jsonify({"error": str(exc)}), 404

    subtotal = subtotal_of(cart)

    if code:
        result = apply_promo(code, subtotal)
        if not result["valid"]:
            return jsonify({
                "error": result["reason"],
                "subtotal": result["subtotal"],
                "discount": result["discount"],
                "total": result["total"],
                "code": result["code"],
                "valid": False,
            }), 400
    else:
        result = {"subtotal": subtotal, "discount": 0.0, "total": subtotal, "code": None, "valid": True}

    total = result["total"]
    return jsonify({
        "session_id": session_id,
        "items": cart,
        "subtotal": subtotal,
        "discount": result["discount"],
        "total": total,
        "code": result["code"],
        "valid": True,
    }), 200


@app.post("/process_payment")
def process_payment():
    """Charge a checkout. Mirrors the pre-existing gateway contract. """"
    payload = request.get_json(silent=True) or {}
    amount = payload.get("amount") or payload.get("total")

    if amount is None:
        return jsonify({"error": "amount is required"}), 400

    try:
        amount = float(amount)
    except (TypeError, ValueError):
        return jsonify({"error": "amount must be a number"}), 400

    if amount < 0:
        return jsonify({"error": "amount must be >= 0"}), 400

    return jsonify({
        "status": "paid",
        "amount": amount,
        "transaction_id": f"txn_{int(amount * 100)}",
    }), 200


# In-memory cart sessions. session_id -> list of {"name", "price", "qty"}
CARTS: dict[str, list[dict]] = {}


def add_item(session_id: str, name: str, price: float, qty: int) -> list[dict]:
    """Add (or increment) an item line in the cart identified by ``session_id``."""
    cart = CARTS.setdefault(session_id, [])

    for line in cart:
        if line["name"] == name:
            line["qty"] += qty
            return cart

    cart.append({"name": name, "price": float(price), "qty": int(qty)})
    return cart


# Backwards-compatible alias used by some older call sites / tests.
add_to_cart_item = add_item


if __name__ == "__main__":  # pragma: no cover - manual run entrypoint
    app.run(host="0.0.0.0", port=5000, debug=False)
