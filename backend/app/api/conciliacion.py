from fastapi import APIRouter, UploadFile, File
import pandas as pd
from app.services.conciliador import MotorConciliacion

router = APIRouter(prefix="/api/v1", tags=["conciliacion"])
motor = MotorConciliacion()

@router.post("/conciliar")
async def conciliar(
    pagos: UploadFile = File(...),
    operaciones: UploadFile = File(...)
):
    df_pagos = pd.read_csv(pagos.file)
    df_ops = pd.read_csv(operaciones.file)
    resultados = motor.conciliar(df_pagos, df_ops)
    return {
        "total": len(resultados),
        "por_estado": {e.value: sum(1 for r in resultados if r.estado == e)
                       for e in set(r.estado for r in resultados)},
        "resultados": [r.dict() for r in resultados]
    }