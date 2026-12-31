from typing import Any

from app.services.reconciliation.validation import FieldResult, is_missing


SUPPORTED_CURRENCIES = frozenset({"MXN", "ARS", "COP"})


def validate_currency(value: Any, allowed_currencies: frozenset[str] = SUPPORTED_CURRENCIES) -> FieldResult:
    if is_missing(value) or (isinstance(value, str) and not value.strip()):
        return FieldResult(None, "CURRENCY_MISSING", "La moneda está vacía.")
    currency = str(value).strip().upper()
    if currency not in allowed_currencies:
        return FieldResult(None, "CURRENCY_UNSUPPORTED", f"Moneda no soportada: {currency}.")
    return FieldResult(currency)
