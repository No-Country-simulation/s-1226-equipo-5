"""
Generador de Dataset de Prueba para AI Financial Agent
Genera 250 registros distribuidos entre operaciones del sistema y extracto bancario
Incluye casos de borde: coincidencias exactas, diferencias, duplicados, sin correspondencia, etc.
"""

import pandas as pd
import numpy as np
from faker import Faker
from datetime import datetime, timedelta
import random

# Inicializar Faker para datos realistas
fake = Faker('es_MX')  # Configurado para México (mercado principal)
Faker.seed(42)  # Semilla para reproducibilidad
np.random.seed(42)
random.seed(42)

# ============================================================================
# CONFIGURACIÓN DE CANTIDADES
# ============================================================================
TOTAL_OPERACIONES = 150  # Facturas/ventas registradas en el sistema
TOTAL_PAGOS = 100        # Pagos recibidos en el extracto bancario
# Total: 250 registros

# ============================================================================
# GENERACIÓN DE OPERACIONES DEL SISTEMA
# ============================================================================
def generar_operaciones():
    """
    Genera operaciones (facturas/ventas) del sistema con diferentes estados
    """
    operaciones = []
    
    # Generar fechas aleatorias en los últimos 90 días
    fecha_base = datetime.now()
    
    for i in range(1, TOTAL_OPERACIONES + 1):
        # ID único de operación
        id_operacion = f"OP-{i:05d}"
        
        # Fecha aleatoria (últimos 90 días)
        dias_atras = random.randint(1, 90)
        fecha = fecha_base - timedelta(days=dias_atras)
        
        # Importe aleatorio (entre $1,000 y $500,000 MXN)
        importe = round(random.uniform(1000, 500000), 2)
        
        # Cliente ficticio
        cliente = fake.company()
        
        # Referencia (número de factura)
        referencia = f"FACT-{i:04d}"
        
        # Estado inicial
        estados = ['PENDIENTE', 'PARCIAL', 'CONCILIADA', 'VENCIDA']
        estado = random.choice(estados)
        
        # Descripción del producto/servicio
        productos = [
            'Material de construcción',
            'Herramientas eléctricas',
            'Tornillería y fijaciones',
            'Pinturas y acabados',
            'Material eléctrico',
            'Plomería',
            'Ferretería general'
        ]
        descripcion = random.choice(productos)
        
        operaciones.append({
            'id_operacion': id_operacion,
            'fecha': fecha.strftime('%Y-%m-%d'),
            'cliente': cliente,
            'importe': importe,
            'referencia': referencia,
            'descripcion': descripcion,
            'estado': estado
        })
    
    return pd.DataFrame(operaciones)

# ============================================================================
# GENERACIÓN DE PAGOS BANCARIOS
# ============================================================================
def generar_pagos(operaciones_df):
    """
    Genera pagos bancarios con diferentes escenarios:
    - Coincidencias exactas
    - Diferencias de centavos
    - Diferencias de fechas
    - Pagos duplicados
    - Pagos sin correspondencia
    - Referencias con errores tipográficos
    - Pagos parciales
    """
    pagos = []
    fecha_base = datetime.now()
    
    # Contadores para distribución de casos
    idx_op = 0
    casos_generados = {
        'exactos': 0,
        'diferencia_centavos': 0,
        'diferencia_fecha': 0,
        'duplicados': 0,
        'sin_correspondencia': 0,
        'referencia_incompleta': 0,
        'pago_parcial': 0
    }
    
    # Distribución aproximada de casos (ajustable)
    # 40% coincidencias exactas
    # 15% diferencias de centavos
    # 10% diferencias de fecha
    # 5% duplicados
    # 15% sin correspondencia
    # 10% referencias incompletas
    # 5% pagos parciales
    
    for i in range(1, TOTAL_PAGOS + 1):
        # ID único de pago
        id_pago = f"PAG-{i:05d}"
        
        # Fecha aleatoria (últimos 90 días)
        dias_atras = random.randint(1, 90)
        fecha = fecha_base - timedelta(days=dias_atras)
        
        # Banco ficticio
        bancos = ['BBVA', 'Banorte', 'Santander', 'Banamex', 'HSBC', 'Scotiabank']
        banco = random.choice(bancos)
        
        # Determinar tipo de caso
        caso = random.choices(
            ['exacto', 'centavos', 'fecha', 'duplicado', 'sin_corr', 'ref_incompleta', 'parcial'],
            weights=[40, 15, 10, 5, 15, 10, 5],
            k=1
        )[0]
        
        if caso == 'exacto' and idx_op < len(operaciones_df):
            # Coincidencia exacta con una operación
            op = operaciones_df.iloc[idx_op]
            importe = op['importe']
            referencia = op['referencia']
            fecha = datetime.strptime(op['fecha'], '%Y-%m-%d') + timedelta(days=random.randint(1, 5))
            casos_generados['exactos'] += 1
            idx_op += 1
            
        elif caso == 'centavos' and idx_op < len(operaciones_df):
            # Diferencia de centavos (para probar IA)
            op = operaciones_df.iloc[idx_op]
            importe = round(op['importe'] + random.uniform(-0.99, 0.99), 2)
            referencia = op['referencia']
            fecha = datetime.strptime(op['fecha'], '%Y-%m-%d') + timedelta(days=random.randint(1, 5))
            casos_generados['diferencia_centavos'] += 1
            idx_op += 1
            
        elif caso == 'fecha' and idx_op < len(operaciones_df):
            # Diferencia de fecha (pago fuera de rango esperado)
            op = operaciones_df.iloc[idx_op]
            importe = op['importe']
            referencia = op['referencia']
            fecha = datetime.strptime(op['fecha'], '%Y-%m-%d') + timedelta(days=random.randint(10, 30))
            casos_generados['diferencia_fecha'] += 1
            idx_op += 1
            
        elif caso == 'duplicado' and idx_op < len(operaciones_df):
            # Pago duplicado (mismo importe y referencia)
            op = operaciones_df.iloc[idx_op]
            importe = op['importe']
            referencia = op['referencia']
            fecha = datetime.strptime(op['fecha'], '%Y-%m-%d') + timedelta(days=random.randint(1, 2))
            casos_generados['duplicados'] += 1
            # No incrementar idx_op para permitir otro duplicado
            
        elif caso == 'sin_corr':
            # Pago sin correspondencia (no hay operación que coincida)
            importe = round(random.uniform(5000, 100000), 2)
            referencia = f"REF-{random.randint(10000, 99999)}"
            casos_generados['sin_correspondencia'] += 1
            
        elif caso == 'ref_incompleta' and idx_op < len(operaciones_df):
            # Referencia con errores tipográficos o incompleta
            op = operaciones_df.iloc[idx_op]
            importe = op['importe']
            # Simular errores en la referencia
            errores = [
                op['referencia'].replace('FACT', 'FC'),  # Abreviación
                op['referencia'][:-2],  # Incompleta
                f"FACTURA {op['referencia'].split('-')[1]}",  # Formato diferente
                op['referencia'].lower()  # Minúsculas
            ]
            referencia = random.choice(errores)
            fecha = datetime.strptime(op['fecha'], '%Y-%m-%d') + timedelta(days=random.randint(1, 5))
            casos_generados['referencia_incompleta'] += 1
            idx_op += 1
            
        elif caso == 'parcial' and idx_op < len(operaciones_df):
            # Pago parcial (solo cubre parte del importe)
            op = operaciones_df.iloc[idx_op]
            importe = round(op['importe'] * random.uniform(0.3, 0.7), 2)
            referencia = op['referencia']
            fecha = datetime.strptime(op['fecha'], '%Y-%m-%d') + timedelta(days=random.randint(1, 5))
            casos_generados['pago_parcial'] += 1
            idx_op += 1
            
        else:
            # Fallback: pago sin correspondencia
            importe = round(random.uniform(5000, 100000), 2)
            referencia = f"REF-{random.randint(10000, 99999)}"
            casos_generados['sin_correspondencia'] += 1
        
        # Concepto del pago (simula referencia bancaria)
        conceptos = [
            f"PAGO {referencia}",
            f"TRANSFERENCIA {referencia}",
            f"DEP {referencia}",
            referencia,
            f"PAGO FACTURA {referencia.split('-')[1] if '-' in referencia else referencia}"
        ]
        concepto = random.choice(conceptos)
        
        pagos.append({
            'id_pago': id_pago,
            'fecha': fecha.strftime('%Y-%m-%d'),
            'banco': banco,
            'importe': importe,
            'referencia': referencia,
            'concepto': concepto,
            'tipo_movimiento': 'ABONO'
        })
    
    print("\n" + "="*70)
    print("DISTRIBUCIÓN DE CASOS GENERADOS EN PAGOS BANCARIOS")
    print("="*70)
    for caso, cantidad in casos_generados.items():
        print(f"{caso.replace('_', ' ').title():30s}: {cantidad:3d} registros")
    print("="*70)
    
    return pd.DataFrame(pagos)

# ============================================================================
# GENERACIÓN Y GUARDADO DE ARCHIVOS
# ============================================================================
def main():
    print("\n" + "="*70)
    print("GENERADOR DE DATASET DE PRUEBA - AI FINANCIAL AGENT")
    print("="*70)
    print(f"\nGenerando {TOTAL_OPERACIONES} operaciones del sistema...")
    operaciones_df = generar_operaciones()
    
    print(f"Generando {TOTAL_PAGOS} pagos bancarios...")
    pagos_df = generar_pagos(operaciones_df)
    
    # Guardar en CSV
    nombre_archivo_ops = 'operaciones_sistema.csv'
    nombre_archivo_pagos = 'extracto_bancario.csv'
    
    operaciones_df.to_csv(nombre_archivo_ops, index=False, encoding='utf-8')
    pagos_df.to_csv(nombre_archivo_pagos, index=False, encoding='utf-8')
    
       # ✅ CORRECTO
    print(f"\n✓ Archivo generado: {nombre_archivo_ops} ({len(operaciones_df)} registros)")
    print(f"✓ Archivo generado: {nombre_archivo_pagos} ({len(pagos_df)} registros)")
    print(f"\nTOTAL DE REGISTROS: {len(operaciones_df) + len(pagos_df)}")
    print("="*70)
    
    # Mostrar muestras de los datos
    print("\nMUESTRA DE OPERACIONES (primeros 5 registros):")
    print(operaciones_df.head())
    
    print("\nMUESTRA DE PAGOS BANCARIOS (primeros 5 registros):")
    print(pagos_df.head())
    
    # Estadísticas básicas
    print("\n" + "="*70)
    print("ESTADÍSTICAS DEL DATASET")
    print("="*70)
    print(f"\nOperaciones del Sistema:")
    print(f"  - Total: {len(operaciones_df)}")
    print(f"  - Importe total: ${operaciones_df['importe'].sum():,.2f} MXN")
    print(f"  - Importe promedio: ${operaciones_df['importe'].mean():,.2f} MXN")
    print(f"  - Rango de fechas: {operaciones_df['fecha'].min()} a {operaciones_df['fecha'].max()}")
    
    print(f"\nPagos Bancarios:")
    print(f"  - Total: {len(pagos_df)}")
    print(f"  - Importe total: ${pagos_df['importe'].sum():,.2f} MXN")
    print(f"  - Importe promedio: ${pagos_df['importe'].mean():,.2f} MXN")
    print(f"  - Rango de fechas: {pagos_df['fecha'].min()} a {pagos_df['fecha'].max()}")
    print("="*70)

if __name__ == "__main__":
    main()