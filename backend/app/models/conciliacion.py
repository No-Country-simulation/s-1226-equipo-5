from enum import Enum
from pydantic import BaseModel
from typing import Optional

class EstadoConciliacion(str, Enum):
    CONCILIADA = "Conciliada"
    SIN_CORRESPONDENCIA = "Sin correspondencia"
    DUPLICADA = "Duplicada"
    DIFERENCIA_IMPORTE = "Diferencia de importe"
    DIFERENCIA_FECHA = "Diferencia de fecha"
    INCOMPLETA = "Incompleta"
    PENDIENTE_REVISION = "Pendiente de revisión"

class ResultadoConciliacion(BaseModel):
    id_pago: str
    id_operacion: Optional[str] = None
    estado: EstadoConciliacion
    motivo: str
    importe_pago: Optional[float] = None
    importe_operacion: Optional[float] = None
    diferencia_importe: Optional[float] = None
    diferencia_dias: Optional[int] = None