"""Unit tests for cart-service promo codes.

Run from the repository root with:
    python -m unittest discover -s tests -v
"""

import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "cart-service"))

from promo import (
    EXPIRED_CODE,
    PromoError,
    apply_promo,
    quote_total,
    validate_promo,
    valid_codes,
)


class PromoCatalogTests(unittest.TestCase):
    def test_metal10_is_active(self) -> None:
        promo = validate_promo("METAL10")
        self.assertEqual(promo["code"], "METAL10")
        self.assertEqual(promo["percent_off"], 10.0)
        self.assertIn("METAL10", valid_codes())

    def test_lowercase_code_is_normalized(self) -> None:
        promo = validate_promo("metal10")
        self.assertEqual(promo["code"], "METAL10")

    def test_expired_code_is_rejected(self) -> None:
        with self.assertRaises(PromoError) as ctx:
            validate_promo(EXPIRED_CODE)
        self.assertIn("expired", str(ctx.exception).lower())

    def test_unknown_code_is_rejected(self) -> None:
        with self.assertRaises(PromoError):
            validate_promo("NOTAFROMTHETHEOTHERSIDE")

    def test_empty_code_is_rejected(self) -> None:
        with self.assertRaises(PromoError):
            validate_promo("")


class PromoQuoteTests(unittest.TestCase):
    def test_metal10_discount_is_ten_percent(self) -> None:
        result = apply_promo(100.0, "METAL10")
        self.assertEqual(result["discount"], 10.0)
        self.assertEqual(result["total"], 90.0)
        self.assertTrue(result["valid"])

    def test_expiry_and_invalid_codes_are_rejected(self) -> None:
        for code in (EXPIRED_CODE, "BOGUS", " "):
            with self.subTest(code=code):
                with self.assertRaises(PromoError):
                    apply_promo(100.0, code)

    def test_negative_subtotal_is_rejected(self) -> None:
        with self.assertRaises(ValueError):
            quote_total(-1.0, 10.0)

    def test_rounding_is_two_decimal_places(self) -> None:
        total, discount = quote_total(19.99, 10.0)
        self.assertEqual(discount, 2.0)
        self.assertEqual(total, 17.99)


if __name__ == "__main__":  # pragma: no cover
    unittest.main()
