from enum import Enum


class ReconciliationStatus(str, Enum):
    """Estados oficiales del resultado (RF-28); no representan errores técnicos."""

    AUTO_RECONCILED = "conciliado automáticamente"
    POSSIBLE_MATCH = "posible coincidencia"
    REQUIRES_REVIEW = "requiere revisión"
    DISCREPANCY_DETECTED = "discrepancia detectada"
    PENDING_RECONCILIATION = "pendiente de conciliación"
    REJECTED = "rechazado"
