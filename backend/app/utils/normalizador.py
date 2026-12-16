import re
from datetime import datetime
from typing import Optional

def normalizar_referencia(ref: str) -> str:
    """Unifica FACT-0001, FC-0001, factura 1 → FACT-0001"""
    if not ref:
        return ""
    ref = ref.strip().upper()
    ref = re.sub(r'^(FACT|FC|FACTURA)[A-Z]*[-\s]?', 'FACT-', ref)
    ref = re.sub(r'\s+', '', ref)
    return ref

def normalizar_fecha(f: str) -> Optional[datetime]:
    if not f:
        return None
    for fmt in ('%Y-%m-%d', '%d/%m/%Y'):
        try:
            return datetime.strptime(f.strip(), fmt)
        except ValueError:
            continue
    return None

def normalizar_importe(v) -> Optional[float]:
    if v in (None, ''):
        return None
    try:
        return round(float(v), 2)
    except (ValueError, TypeError):
        return None