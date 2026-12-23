"""Shared fixtures: temp SQLite DBs and Flask test clients."""

from __future__ import annotations

import importlib.util
import sqlite3
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
CART_DIR = ROOT / "cart-service"


class _SqliteCursor:
    def __init__(self, conn: sqlite3.Connection):
        self._conn = conn
        self._cur = conn.cursor()

    def execute(self, sql, params=None):
        sql = sql.replace("%s", "?")
        if params is None:
            self._cur.execute(sql)
        else:
            self._cur.execute(sql, params)
        return self

    def fetchall(self):
        rows = self._cur.fetchall()
        return [dict(row) for row in rows]

    def fetchone(self):
        row = self._cur.fetchone()
        return dict(row) if row is not None else None

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc, tb):
        self._cur.close()
        return False


class SqliteConn:
    def __init__(self, path: str):
        self._conn = sqlite3.connect(path)
        self._conn.row_factory = sqlite3.Row

    def cursor(self, cursor_factory=None):
        return _SqliteCursor(self._conn)

    def commit(self):
        self._conn.commit()

    def close(self):
        self._conn.close()

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc, tb):
        if exc_type is None:
            self._conn.commit()
        self._conn.close()
        return False


def _load_module(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


@pytest.fixture()
def cart_db(tmp_path, monkeypatch):
    db_path = tmp_path / "cart.db"
    monkeypatch.setenv("CART_DB_PATH", str(db_path))
    return db_path


@pytest.fixture()
def cart_app(cart_db, monkeypatch):
    sys.modules.pop("cart_app", None)
    module = _load_module("cart_app", CART_DIR / "app.py")
    module.CART_DB_PATH = str(cart_db)
    module.init_cart_db()
    module.app.config["TESTING"] = True
    module.app.config["SECRET_KEY"] = "test-cart"
    return module


@pytest.fixture()
def cart_client(cart_app):
    return cart_app.app.test_client()


@pytest.fixture()
def store_db(tmp_path):
    db_path = tmp_path / "store.db"
    conn = sqlite3.connect(db_path)
    conn.execute(
        """CREATE TABLE albums (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            artist TEXT NOT NULL,
            price REAL NOT NULL,
            cover_url TEXT,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )"""
    )
    conn.execute(
        """CREATE TABLE orders (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            album_id INTEGER,
            quantity INTEGER,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )"""
    )
    conn.execute(
        "INSERT INTO albums (name, artist, price, cover_url) VALUES (?, ?, ?, ?)",
        ("Vulgar Display of Power", "Pantera", 19.99, "/static/covers/pantera.jpg"),
    )
    conn.commit()
    conn.close()
    return db_path


@pytest.fixture()
def store_app(store_db, monkeypatch):
    sys.modules.pop("store_app", None)
    module = _load_module("store_app", ROOT / "app.py")
    monkeypatch.setattr(module, "get_db_connection", lambda: SqliteConn(str(store_db)))
    module.app.config["TESTING"] = True
    module.app.config["SECRET_KEY"] = "test-store"
    return module


@pytest.fixture()
def store_client(store_app):
    return store_app.app.test_client()
