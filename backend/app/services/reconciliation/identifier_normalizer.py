import re
from typing import Any

from app.services.reconciliation.validation import FieldResult, is_missing


_WHITESPACE = re.compile(r"\s+")


def normalize_identifier(value: Any) -> FieldResult:
    """Trim, collapse whitespace, and uppercase while preserving punctuation/zeros."""
    if is_missing(value):
        return FieldResult(None, "IDENTIFIER_MISSING", "El identificador está vacío.")
    normalized = _WHITESPACE.sub(" ", str(value).strip()).upper()
    if not normalized:
        return FieldResult(None, "IDENTIFIER_MISSING", "El identificador está vacío.")
    return FieldResult(normalized)
