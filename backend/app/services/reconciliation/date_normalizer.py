from datetime import date, datetime
from enum import Enum
from typing import Any

from app.services.reconciliation.validation import FieldResult, is_missing


class DatePolicy(str, Enum):
    DMY = "DMY"
    MDY = "MDY"
    STRICT = "STRICT"


def normalize_date(value: Any, policy: DatePolicy = DatePolicy.DMY) -> FieldResult:
    """Return an ISO calendar date; DMY is the default for the project's locale.

    ISO dates and ISO timestamps are parsed before locale-specific formats. In
    STRICT mode, ambiguous slash dates such as 03/04/2026 are reported instead
    of guessed. The original value is never mutated.
    """
    if not isinstance(policy, DatePolicy):
        try:
            policy = DatePolicy(policy)
        except (TypeError, ValueError):
            return FieldResult(None, "DATE_POLICY_INVALID", "La política de fecha debe ser DMY, MDY o STRICT.")

    if is_missing(value):
        return FieldResult(None, "DATE_MISSING", "La fecha está vacía.")

    raw = str(value).strip()
    if not raw:
        return FieldResult(None, "DATE_MISSING", "La fecha está vacía.")

    parsed: date | None = None
    # ISO date and timestamp, including an optional timezone suffix.
    try:
        parsed_dt = datetime.fromisoformat(raw.replace("Z", "+00:00"))
        parsed = parsed_dt.date()
    except ValueError:
        try:
            parsed = date.fromisoformat(raw)
        except ValueError:
            pass

    if parsed is None:
        for separator in ("/", "-", "."):
            parts = raw.split(separator)
            if len(parts) != 3 or not all(part.isdigit() for part in parts):
                continue
            first, second, third = parts
            if len(first) == 4:
                year, month, day = int(first), int(second), int(third)
            else:
                if len(third) != 4:
                    continue
                if policy == DatePolicy.STRICT and int(first) <= 12 and int(second) <= 12 and first != second:
                    return FieldResult(None, "DATE_AMBIGUOUS", "La fecha puede interpretarse como día/mes o mes/día.")
                day, month = (int(first), int(second)) if policy != DatePolicy.MDY else (int(second), int(first))
                year = int(third)
            try:
                parsed = date(year, month, day)
            except ValueError:
                return FieldResult(None, "DATE_INVALID", "La fecha no existe en el calendario.")
            break

    if parsed is None:
        return FieldResult(None, "DATE_INVALID", "Formato de fecha no reconocido.")
    return FieldResult(parsed.isoformat())
