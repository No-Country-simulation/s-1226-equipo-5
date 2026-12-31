from dataclasses import dataclass
from typing import Any


def is_missing(value: Any) -> bool:
    """Recognize Python and common Pandas/NumPy scalar missing values."""
    if value is None or value.__class__.__name__ in {"NAType", "NaTType"}:
        return True
    try:
        return bool(value != value)  # NaN and numpy NaT compare unequal to themselves.
    except (TypeError, ValueError):
        return False


@dataclass(frozen=True)
class FieldResult:
    value: str | None
    error_code: str | None = None
    message: str | None = None

    @property
    def valid(self) -> bool:
        return self.error_code is None


@dataclass(frozen=True)
class ValidationIssue:
    field: str
    error_code: str
    message: str
    original_value: Any = None

    def as_dict(self) -> dict[str, Any]:
        return {
            "field": self.field,
            "error_code": self.error_code,
            "message": self.message,
            "original_value": self.original_value,
        }
