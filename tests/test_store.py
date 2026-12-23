"""Store service health and routes using a temporary SQLite DB."""

from __future__ import annotations


def test_store_health(store_client):
    response = store_client.get("/health")
    assert response.status_code == 200
    body = response.get_json()
    assert body["status"] == "ok"
    assert body["service"] == "store"


def test_store_index_lists_album(store_client):
    response = store_client.get("/")
    assert response.status_code == 200
    text = response.get_data(as_text=True)
    assert "Pantera" in text
    assert "Vulgar Display of Power" in text


def test_store_album_api(store_client):
    response = store_client.get("/api/album/1")
    assert response.status_code == 200
    body = response.get_json()
    assert body["artist"] == "Pantera"
    assert body["price"] == 19.99


def test_store_album_api_missing(store_client):
    response = store_client.get("/api/album/999")
    assert response.status_code == 404


def test_store_cart_route_without_cart_service(store_client):
    response = store_client.get("/cart")
    assert response.status_code in (200, 503, 504)
