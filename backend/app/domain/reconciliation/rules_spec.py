"""Parámetros iniciales documentados en docs/reconciliation-rules.md.

Son valores propuestos pendientes de validación del equipo, no un motor ejecutable.
"""

from dataclasses import dataclass
from decimal import Decimal


@dataclass(frozen=True)
class ReconciliationRules:
    version: str = "1.0.0"
    exact_amount_tolerance: Decimal = Decimal("0.01")
    partial_amount_absolute_tolerance: Decimal = Decimal("1.00")
    partial_amount_percentage_tolerance: Decimal = Decimal("0.005")
    partial_date_window_days: int = 3
    base_currency: str = "MXN"
    duplicate_requires_confirmed_payment: bool = True
    require_unique_candidate_for_auto_match: bool = True


DEFAULT_RULES = ReconciliationRules()
