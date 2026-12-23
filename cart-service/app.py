"""Minimal cart service with promo-quote endpoint.

Implemented for ASDLC issue #4: checkout promo codes (METAL10).
"""

from __future__ import annotations

import json
from http.server import BaseHTTPRequestHandler, HTTPServer
from urllib.parse import parse_qs, urlparse

from promo import EXPIRED_CODE, PromoError, valid_codes, validate_promo, quote_total

HOST = "0.0.0.0"
PORT = 8000


class CartHandler(BaseHTTPRequestHandler):
    def _send_json(self, status: int, payload: dict) -> None:
        body = json.dumps(payload, indent=2).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self) -> None:  # noqa: N802
        parsed = urlparse(self.path)
        if parsed.path == "/healthz":
            self._send_json(200, {"status": "ok"})
            return

        if parsed.path == "/promo_quote":
            self._promo_quote(parsed)
            return

        self._send_json(404, {"error": "not found", "path": parsed.path})

    def _promo_quote(self, parsed) -> None:
        params = parse_qs(parsed.query)
        code = (params.get("code", [""])[0] or "").strip().upper()
        session_id = (params.get("session_id", [""])[0] or "").strip()\n
        try:
            quote = validate_promo(code)
        except PromoError as exc:
            self._send_json(
                400,
                {
                    "session_id": session_id,
                    "code": code,
                    "valid": False,
                    "subtotal": 0.0,
                    "discount": 0.0,
                    "total": 0.0,
                    "error": str(exc),
                },
            )
            return

        subtotal = 100.0  # Demo cart subtotal; replace with live cart retrieval in production.
        total, discount = quote_total(subtotal, quote["percent_off"])
        self._send_json(
            200,
            {
                "session_id": session_id,
                "code": code,
                "valid": True,
                "subtotal": subtotal,
                "discount": discount,
                "total": total,
                "description": quote["description"],
            },
        )

    def log_message(self, fmt: str, *args) -> None:  # noqa: A003
        return


if __name__ == "__main__":  # pragma: no cover
    print(f"Cart service on http://{HOST}:{PORT}/promo_quote")
    HTTPServer((HOST, PORT), CartHandler).serve_forever()
