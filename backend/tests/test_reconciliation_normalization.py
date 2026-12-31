import unittest
from decimal import Decimal

from app.services.reconciliation.amount_validator import validate_amount
from app.services.reconciliation.currency_validator import validate_currency
from app.services.reconciliation.date_normalizer import DatePolicy, normalize_date
from app.services.reconciliation.identifier_normalizer import normalize_identifier


class ReconciliationNormalizationTests(unittest.TestCase):
    def test_date_formats_become_iso_without_guess_in_strict_mode(self):
        self.assertEqual(normalize_date("25/10/2026").value, "2026-10-25")
        self.assertEqual(normalize_date("2026-10-25T11:30:00Z").value, "2026-10-25")
        result = normalize_date("03/04/2026", DatePolicy.STRICT)
        self.assertEqual(result.error_code, "DATE_AMBIGUOUS")
        self.assertEqual(normalize_date("03-04-2026", DatePolicy.STRICT).error_code, "DATE_AMBIGUOUS")
        self.assertEqual(normalize_date("not a date").error_code, "DATE_INVALID")

    def test_identifiers_keep_zeroes_and_punctuation(self):
        self.assertEqual(normalize_identifier("  fact-  0007 ").value, "FACT- 0007")
        self.assertEqual(normalize_identifier(None).error_code, "IDENTIFIER_MISSING")

    def test_amount_uses_decimal_and_rejects_non_finite_or_disallowed_signs(self):
        self.assertEqual(validate_amount("1.234,56").value, "1234.56")
        self.assertEqual(validate_amount("1,234.56").value, "1234.56")
        self.assertEqual(validate_amount("2.35").value, "2.35")
        self.assertEqual(validate_amount("NaN").error_code, "AMOUNT_INVALID")
        self.assertEqual(validate_amount(float("nan")).error_code, "AMOUNT_INVALID")
        self.assertEqual(validate_amount("Infinity").error_code, "AMOUNT_INVALID")
        self.assertEqual(validate_amount("0").error_code, "AMOUNT_ZERO")
        self.assertEqual(validate_amount("-2").error_code, "AMOUNT_NEGATIVE")
        self.assertEqual(validate_amount(Decimal("2.35")).value, "2.35")

    def test_currency_is_canonical_and_limited_to_project_catalog(self):
        self.assertEqual(validate_currency(" cop ").value, "COP")
        self.assertEqual(validate_currency("").error_code, "CURRENCY_MISSING")
        self.assertEqual(validate_currency("USD").error_code, "CURRENCY_UNSUPPORTED")


if __name__ == "__main__":
    unittest.main()
