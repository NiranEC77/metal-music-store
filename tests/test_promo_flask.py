"""Flask integration tests for checkout promo codes."""

SESSION = "sess-promo-1"


def _add(client):
    return client.post(
        "/add_to_cart",
        data={
            "album_id": "1",
            "album_name": "Vulgar Display of Power",
            "artist": "Pantera",
            "price": "19.99",
            "quantity": "2",
            "cover_url": "/static/covers/pantera.jpg",
            "session_id": SESSION,
        },
    )


def test_promo_quote_metal10_is_ten_percent(cart_client):
    _add(cart_client)
    response = cart_client.get(f"/promo_quote?session_id={SESSION}&code=METAL10")
    assert response.status_code == 200
    body = response.get_json()
    assert body["valid"] is True
    assert body["subtotal"] == 39.98
    assert body["discount"] == 4.00
    assert body["total"] == 35.98
    assert body["code"] == "METAL10"


def test_promo_quote_invalid_code_keeps_total(cart_client):
    _add(cart_client)
    response = cart_client.get(f"/promo_quote?session_id={SESSION}&code=NOTAREALCODE")
    body = response.get_json()
    assert body["valid"] is False
    assert body["discount"] == 0
    assert body["total"] == 39.98


def test_promo_quote_expired_code_keeps_total(cart_client):
    _add(cart_client)
    response = cart_client.get(f"/promo_quote?session_id={SESSION}&code=EXPIRED1")
    body = response.get_json()
    assert body["valid"] is False
    assert body["total"] == 39.98


def test_checkout_applies_metal10(cart_client):
    _add(cart_client)
    response = cart_client.get(f"/checkout?session_id={SESSION}&code=METAL10")
    assert response.status_code == 200
    text = response.get_data(as_text=True)
    assert "35.98" in text
    assert "METAL10" in text
