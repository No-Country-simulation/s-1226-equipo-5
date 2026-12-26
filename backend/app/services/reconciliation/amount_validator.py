from dataclasses import dataclass
from decimal import Decimal, InvalidOperation
from math import isnan
from typing import Any

from app.services.reconciliation.validation import FieldResult, is_missing


@dataclass(frozen=True)
class AmountPolicy:
    allow_zero: bool = False
    allow_negative: bool = False


def _parse_amount_text(raw: str) -> Decimal:
    text = raw.strip().replace("\u00a0", "").replace(" ", "")
    if not text:
        raise InvalidOperation

    if "," in text and "." in text:
        decimal_separator = "," if text.rfind(",") > text.rfind(".") else "."
        thousands_separator = "." if decimal_separator == "," else ","
        integer_part, fractional_part = text.rsplit(decimal_separator, 1)
        groups = integer_part.lstrip("-+").split(thousands_separator)
        if not fractional_part.isdigit() or any(not group.isdigit() for group in groups):
            raise InvalidOperation
        if len(groups) > 1 and (not 1 <= len(groups[0]) <= 3 or any(len(group) != 3 for group in groups[1:])):
            raise InvalidOperation
        text = "".join(groups) + "." + fractional_part
        if integer_part.startswith("-"):
            text = "-" + text
        elif integer_part.startswith("+"):
            text = "+" + text
    elif "," in text or "." in text:
        separator = "," if "," in text else "."
        if text.count(separator) > 1:
            groups = text.lstrip("-+").split(separator)
            if any(not group.isdigit() for group in groups) or not 1 <= len(groups[0]) <= 3 or any(len(group) != 3 for group in groups[1:]):
                raise InvalidOperation
            sign = "-" if text.startswith("-") else "+" if text.startswith("+") else ""
            text = sign + "".join(groups)
        else:
            integer_part, fractional_part = text.rsplit(separator, 1)
            if not fractional_part.isdigit():
                raise InvalidOperation
            # A single three-digit suffix is treated as a thousands group.
            if len(fractional_part) == 3 and integer_part.lstrip("-+").isdigit():
                text = integer_part + fractional_part
            else:
                text = integer_part + "." + fractional_part

    amount = Decimal(text)
    if not amount.is_finite():
        raise InvalidOperation
    return amount


def validate_amount(value: Any, policy: AmountPolicy = AmountPolicy()) -> FieldResult:
    if value is None or (isinstance(value, str) and not value.strip()):
        return FieldResult(None, "AMOUNT_MISSING", "El monto está vacío.")
    if isinstance(value, float) and isnan(value):
        return FieldResult(None, "AMOUNT_INVALID", "El monto debe ser un número decimal finito.")
    if is_missing(value):
        return FieldResult(None, "AMOUNT_MISSING", "El monto está vacío.")
    try:
        amount = value if isinstance(value, Decimal) else _parse_amount_text(str(value))
        if not amount.is_finite():
            raise InvalidOperation
    except (InvalidOperation, ValueError, TypeError):
        return FieldResult(None, "AMOUNT_INVALID", "El monto debe ser un número decimal finito.")

    if amount < 0 and not policy.allow_negative:
        return FieldResult(None, "AMOUNT_NEGATIVE", "Los montos negativos requieren una política explícita.")
    if amount == 0 and not policy.allow_zero:
        return FieldResult(None, "AMOUNT_ZERO", "El monto debe ser distinto de cero.")
    return FieldResult(format(amount, "f"))
