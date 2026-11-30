"""Normalización de identificadores de personas.

Una persona puede figurar con DNI en un aviso y con CUIT en otro. Los 8 dígitos centrales del CUIT
son el DNI, así que todo se normaliza a DNI (sin ceros a la izquierda).
"""
import re
from typing import Optional

PREFIJOS_PERSONA = ("20", "23", "24", "27")


def dni_de(valor: str) -> Optional[str]:
    """DNI normalizado desde un DNI o un CUIT de persona. None si no es una persona identificable.

    Los CUIT de sociedades (30, 33, 34) devuelven None.
    """
    d = re.sub(r"\D", "", valor or "")
    if len(d) == 11:
        return d[2:10].lstrip("0") if d[:2] in PREFIJOS_PERSONA else None
    if 6 <= len(d) <= 8:
        return d.lstrip("0") or None
    return None
