"""
Motor inteligente de conciliación (Desafío 2 del PDF AI_Financial_Agent_mary)
Reglas determinísticas por importe, fecha y referencia.
Clasifica en los 7 estados y explica el motivo.
"""
import pandas as pd
from typing import List
from app.models.conciliacion import ResultadoConciliacion, EstadoConciliacion
from app.utils.normalizador import (
    normalizar_referencia, normalizar_fecha, normalizar_importe
)
from app.core.config import settings


class MotorConciliacion:
    def __init__(self):
        self.tol_dias = settings.FECHA_TOLERANCIA_DIAS
        self.tol_pct = settings.IMPORTE_TOLERANCIA_PCT

    def conciliar(self, pagos: pd.DataFrame, operaciones: pd.DataFrame) -> List[ResultadoConciliacion]:
        # 1. NORMALIZACIÓN
        pagos = pagos.copy()
        ops = operaciones.copy()
        pagos['ref_norm'] = pagos['referencia_pago'].apply(normalizar_referencia)
        pagos['fecha_norm'] = pagos['fecha_pago'].apply(normalizar_fecha)
        pagos['imp_norm'] = pagos['importe_pagado'].apply(normalizar_importe)
        ops['ref_norm'] = ops['referencia'].apply(normalizar_referencia)
        ops['fecha_norm'] = ops['fecha'].apply(normalizar_fecha)
        ops['imp_norm'] = ops['importe'].apply(normalizar_importe)

        # 2. DETECTAR DUPLICADOS
        dup_refs = set(pagos[pagos['ref_norm'].duplicated(keep=False)]['ref_norm']) - {''}

        resultados: List[ResultadoConciliacion] = []
        for _, p in pagos.iterrows():
            ref = p['ref_norm']

            # 3. INCOMPLETA
            if not ref or p['imp_norm'] is None or p['fecha_norm'] is None:
                resultados.append(ResultadoConciliacion(
                    id_pago=p['id_pago'], estado=EstadoConciliacion.INCOMPLETA,
                    motivo="Falta referencia, importe o fecha"
                ))
                continue

            # 4. DUPLICADA
            if ref in dup_refs:
                resultados.append(ResultadoConciliacion(
                    id_pago=p['id_pago'], estado=EstadoConciliacion.DUPLICADA,
                    motivo=f"Referencia {ref} aparece múltiples veces en el extracto"
                ))
                continue

            # 5. Buscar operación por referencia
            match = ops[ops['ref_norm'] == ref]
            if match.empty:
                # Ambiguo: ¿prefijo compartido con varias ops?
                amb = ops[ops['ref_norm'].str.startswith(ref)]
                if len(amb) > 1:
                    resultados.append(ResultadoConciliacion(
                        id_pago=p['id_pago'], estado=EstadoConciliacion.PENDIENTE_REVISION,
                        motivo=f"Referencia ambigua {ref}: coincide con {len(amb)} operaciones"
                    ))
                else:
                    resultados.append(ResultadoConciliacion(
                        id_pago=p['id_pago'], estado=EstadoConciliacion.SIN_CORRESPONDENCIA,
                        motivo=f"No existe operación con referencia {ref}"
                    ))
                continue

            op = match.iloc[0]
            diff_imp = round(abs(p['imp_norm'] - op['imp_norm']), 2)
            diff_dias = abs((p['fecha_norm'] - op['fecha_norm']).days)

            # 6. Reglas determinísticas de clasificación
            if diff_imp < 0.01 and diff_dias == 0:
                estado, motivo = EstadoConciliacion.CONCILIADA, \
                    f"Coincidencia exacta: ref={ref}, importe={p['imp_norm']}, fecha={p['fecha_pago']}"
            elif diff_imp > op['imp_norm'] * self.tol_pct:
                estado, motivo = EstadoConciliacion.DIFERENCIA_IMPORTE, \
                    f"Importe difiere en ${diff_imp} (ref={ref})"
            elif diff_dias > self.tol_dias:
                estado, motivo = EstadoConciliacion.DIFERENCIA_FECHA, \
                    f"Fecha difiere en {diff_dias} días (ref={ref})"
            else:
                estado, motivo = EstadoConciliacion.PENDIENTE_REVISION, \
                    f"Coincidencia parcial: diff_imp=${diff_imp}, diff_dias={diff_dias}"

            resultados.append(ResultadoConciliacion(
                id_pago=p['id_pago'], id_operacion=op['id_operacion'],
                estado=estado, motivo=motivo,
                importe_pago=p['imp_norm'], importe_operacion=op['imp_norm'],
                diferencia_importe=diff_imp, diferencia_dias=diff_dias
            ))
        return resultados