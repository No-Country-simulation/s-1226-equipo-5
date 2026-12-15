"""
Generador de Dataset de Prueba para AI Financial Agent
======================================================
Cubre los 7 estados del motor de conciliación (PDF AI_Financial_Agent_mary,
sección "Dificultad para realizar seguimiento"):
  1. Conciliada  2. Sin correspondencia  3. Duplicada
  4. Diferencia de importe  5. Diferencia de fecha
  6. Incompleta  7. Pendiente de revisión

Stack: pandas, numpy, faker. Semilla fija → reproducible.
"""

import pandas as pd
import numpy as np
from faker import Faker
from datetime import datetime, timedelta

fake = Faker('es_MX')
Faker.seed(42)
np.random.seed(42)

TOTAL_OPERACIONES = 150
TOTAL_PAGOS = 100

# ============================================================================
# HELPERS
# ============================================================================
def fecha_aleatoria(dias_min=1, dias_max=90):
    base = datetime(2026, 12, 16)
    return base - timedelta(days=int(np.random.randint(dias_min, dias_max)))

def importe_aleatorio(minimo=1000, maximo=500000):
    return round(float(np.random.uniform(minimo, maximo)), 2)

def banco_aleatorio():
    return str(np.random.choice(['BBVA', 'Banorte', 'Santander', 'Banamex', 'HSBC']))

def descripcion_aleatoria():
    productos = ['Material de construcción', 'Herramientas eléctricas',
                 'Tornillería y fijaciones', 'Pinturas y acabados',
                 'Material eléctrico', 'Plomería', 'Ferretería general']
    return str(np.random.choice(productos))

# ============================================================================
# OPERACIONES (ERP) — sin columna estado: el motor lo deriva al comparar
# ============================================================================
def generar_operaciones():
    ops = []
    for i in range(1, TOTAL_OPERACIONES + 1):
        ops.append({
            'id_operacion': f"OP-{i:05d}",
            'fecha': fecha_aleatoria().strftime('%Y-%m-%d'),
            'cliente': fake.company(),
            'importe': importe_aleatorio(),
            'referencia': f"FACT-{i:04d}",
            'descripcion': descripcion_aleatoria(),
        })
    return pd.DataFrame(ops)

# ============================================================================
# PAGOS (extracto) — distribución determinística de los 7 estados
# ============================================================================
def generar_pagos(ops_df):
    pagos = []
    idx = 0

    # 1. CONCILIADA (40) — referencia, importe y fecha idénticos
    for _ in range(40):
        op = ops_df.iloc[idx]
        pagos.append({
            'id_pago': f"PAG-{len(pagos)+1:05d}",
            'fecha_pago': op['fecha'],
            'banco': banco_aleatorio(),
            'importe_pagado': op['importe'],
            'referencia_pago': op['referencia'],
            'concepto': f"PAGO FACTURA {op['referencia'].split('-')[1]}",
            'tipo_movimiento': 'ABONO',
        })
        idx += 1

    # 2. SIN CORRESPONDENCIA (15) — referencia inexistente en el sistema
    for _ in range(15):
        pagos.append({
            'id_pago': f"PAG-{len(pagos)+1:05d}",
            'fecha_pago': fecha_aleatoria().strftime('%Y-%m-%d'),
            'banco': banco_aleatorio(),
            'importe_pagado': importe_aleatorio(5000, 200000),
            'referencia_pago': f"FACT-{9000 + len(pagos):04d}",
            'concepto': 'TRANSFERENCIA RECIBIDA',
            'tipo_movimiento': 'ABONO',
        })

    # 3. DUPLICADA (10 = 5 refs × 2 pagos)
    for _ in range(5):
        op = ops_df.iloc[idx]
        for dup in range(2):
            pagos.append({
                'id_pago': f"PAG-{len(pagos)+1:05d}",
                'fecha_pago': (datetime.strptime(op['fecha'], '%Y-%m-%d')
                               + timedelta(days=dup)).strftime('%Y-%m-%d'),
                'banco': banco_aleatorio(),
                'importe_pagado': op['importe'],
                'referencia_pago': op['referencia'],
                'concepto': f"PAGO DUPLICADO {op['referencia'].split('-')[1]}",
                'tipo_movimiento': 'ABONO',
            })
        idx += 1

    # 4. DIFERENCIA DE IMPORTE (10) — misma ref, monto ±5-15%
    for _ in range(10):
        op = ops_df.iloc[idx]
        variacion = float(np.random.uniform(0.05, 0.15)) * int(np.random.choice([-1, 1]))
        pagos.append({
            'id_pago': f"PAG-{len(pagos)+1:05d}",
            'fecha_pago': op['fecha'],
            'banco': banco_aleatorio(),
            'importe_pagado': round(op['importe'] * (1 + variacion), 2),
            'referencia_pago': op['referencia'],
            'concepto': f"PAGO CON DIFERENCIA {op['referencia'].split('-')[1]}",
            'tipo_movimiento': 'ABONO',
        })
        idx += 1

    # 5. DIFERENCIA DE FECHA (10) — misma ref, fecha ±3-10 días
    for _ in range(10):
        op = ops_df.iloc[idx]
        dias_diff = int(np.random.randint(3, 11)) * int(np.random.choice([-1, 1]))
        fecha_pago = (datetime.strptime(op['fecha'], '%Y-%m-%d')
                      + timedelta(days=dias_diff)).strftime('%Y-%m-%d')
        pagos.append({
            'id_pago': f"PAG-{len(pagos)+1:05d}",
            'fecha_pago': fecha_pago,
            'banco': banco_aleatorio(),
            'importe_pagado': op['importe'],
            'referencia_pago': op['referencia'],
            'concepto': f"PAGO FECHA DISTINTA {op['referencia'].split('-')[1]}",
            'tipo_movimiento': 'ABONO',
        })
        idx += 1

    # 6. INCOMPLETA (5) — campos obligatorios VACÍOS (no cero)
    for i in range(5):
        op = ops_df.iloc[idx]
        if i % 3 == 0:
            ref, imp, fec = '', op['importe'], op['fecha']
        elif i % 3 == 1:
            ref, imp, fec = op['referencia'], '', op['fecha']
        else:
            ref, imp, fec = op['referencia'], op['importe'], ''
        pagos.append({
            'id_pago': f"PAG-{len(pagos)+1:05d}",
            'fecha_pago': fec,
            'banco': banco_aleatorio(),
            'importe_pagado': imp,
            'referencia_pago': ref,
            'concepto': 'PAGO INCOMPLETO',
            'tipo_movimiento': 'ABONO',
        })
        idx += 1

    # 7. PENDIENTE DE REVISIÓN (10) — referencia ambigua (prefijo compartido)
    for _ in range(10):
        op1 = ops_df.iloc[idx]
        ref_ambigua = op1['referencia'][:-2]  # FACT-0050 → FACT-005
        pagos.append({
            'id_pago': f"PAG-{len(pagos)+1:05d}",
            'fecha_pago': op1['fecha'],
            'banco': banco_aleatorio(),
            'importe_pagado': op1['importe'],
            'referencia_pago': ref_ambigua,
            'concepto': f"PAGO AMBIGUO {ref_ambigua}",
            'tipo_movimiento': 'ABONO',
        })
        idx += 2

    return pd.DataFrame(pagos)

# ============================================================================
# MAIN
# ============================================================================
def main():
    print("=" * 70)
    print("GENERADOR DE DATASET - AI FINANCIAL AGENT")
    print("7 estados del motor de conciliación")
    print("=" * 70)

    ops_df = generar_operaciones()
    pagos_df = generar_pagos(ops_df)

    ops_df.to_csv('operaciones_sistema.csv', index=False, encoding='utf-8')
    pagos_df.to_csv('extracto_bancario.csv', index=False, encoding='utf-8')

    print(f"\n✓ operaciones_sistema.csv → {len(ops_df)} registros")
    print(f"✓ extracto_bancario.csv   → {len(pagos_df)} registros")

    print("\nDISTRIBUCIÓN ESPERADA DE ESTADOS:")
    for estado, cant in [('Conciliada', 40), ('Sin correspondencia', 15),
                         ('Duplicada', 10), ('Diferencia de importe', 10),
                         ('Diferencia de fecha', 10), ('Incompleta', 5),
                         ('Pendiente de revisión', 10)]:
        print(f"  {estado:25s}: {cant}")

    print("\nMUESTRA extracto_bancario.csv:")
    print(pagos_df.head(8).to_string(index=False))

if __name__ == "__main__":
    main()