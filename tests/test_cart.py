"""Cart service unit and integration tests against a temporary SQLite DB."""

from __future__ import annotations

import random
import time
from unittest.mock import Mock


SESSION = "sess-cart-1"
ALBUM = {
    "album_id": "1",
    "album_name": "Vulgar Display of Power",
    "artist": "Pantera",
    "price": "19.99",
    "quantity": "2",
    "cover_url": "/static/covers/pantera.jpg",
    "session_id": SESSION,
}


def _add(client, **overrides):
    data = dict(ALBUM)
    data.update(overrides)
    return client.post("/add_to_cart", data=data)


def test_cart_health(cart_client):
    response = cart_client.get("/health")
    assert response.status_code == 200
    assert response.get_json()["status"] == "ok"


def test_empty_cart_renders(cart_client):
    response = cart_client.get(f"/?session_id={SESSION}")
    assert response.status_code == 200
    assert b"cart" in response.data.lower() or b"Cart" in response.data


def test_add_to_cart_and_subtotal(cart_client):
    added = _add(cart_client)
    assert added.status_code == 200
    body = added.get_json()
    assert body["success"] is True
    page = cart_client.get(f"/?session_id={SESSION}")
    assert page.status_code == 200
    text = page.get_data(as_text=True)
    assert "Pantera" in text
    assert "39.98" in text  # 2 * 19.99


def test_add_same_album_increments_quantity(cart_client):
    _add(cart_client, quantity="1")
    _add(cart_client, quantity="2")
    page = cart_client.get(f"/?session_id={SESSION}")
    text = page.get_data(as_text=True)
    assert "59.97" in text  # 3 * 19.99


def test_checkout_shows_total(cart_client):
    _add(cart_client)
    response = cart_client.get(f"/checkout?session_id={SESSION}")
    assert response.status_code == 200
    assert "39.98" in response.get_data(as_text=True)


def test_checkout_empty_redirects_to_cart(cart_client):
    response = cart_client.get(f"/checkout?session_id={SESSION}")
    assert response.status_code == 302
    assert response.headers["Location"].endswith("/")


def _payment_form(**overrides):
    data = {
        "session_id": SESSION,
        "card_number": "4111111111111111",
        "expiry": "12/30",
        "cvv": "123",
        "cardholder_name": "Rex Brown",
        "shipping_first_name": "Rex",
        "shipping_last_name": "Brown",
        "shipping_address": "1 Metal Way",
        "shipping_city": "Dallas",
        "shipping_state": "TX",
        "shipping_zip": "75001",
        "shipping_country": "US",
        "billing_first_name": "Rex",
        "billing_last_name": "Brown",
        "billing_address": "1 Metal Way",
        "billing_city": "Dallas",
        "billing_state": "TX",
        "billing_zip": "75001",
        "billing_country": "US",
        "email": "rex@example.com",
        "phone": "5550100",
    }
    data.update(overrides)
    return data


def test_process_payment_missing_field(cart_client):
    _add(cart_client)
    response = cart_client.post("/process_payment", data=_payment_form(cvv=""))
    assert response.status_code == 200
    assert "Missing" in response.get_data(as_text=True)


def test_process_payment_success_clears_cart(cart_client, cart_app, monkeypatch):
    _add(cart_client)
    monkeypatch.setattr(time, "sleep", lambda _s: None)
    monkeypatch.setattr(random, "random", lambda: 1.0)
    fake = Mock()
    fake.status_code = 201
    monkeypatch.setattr(cart_app.requests, "post", lambda *a, **k: fake)
    response = cart_client.post("/process_payment", data=_payment_form())
    assert response.status_code == 302
    assert "/order_success" in response.headers["Location"]
    page = cart_client.get(f"/?session_id={SESSION}")
    assert "39.98" not in page.get_data(as_text=True)


def test_process_payment_order_service_down(cart_client, cart_app, monkeypatch):
    _add(cart_client)
    monkeypatch.setattr(time, "sleep", lambda _s: None)
    monkeypatch.setattr(random, "random", lambda: 1.0)

    def boom(*_a, **_k):
        raise cart_app.requests.RequestException("down")

    monkeypatch.setattr(cart_app.requests, "post", boom)
    response = cart_client.post("/process_payment", data=_payment_form())
    assert response.status_code == 200
    assert "unavailable" in response.get_data(as_text=True).lower()
