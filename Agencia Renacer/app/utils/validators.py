# =============================================================================
# app/utils/validators.py - Validadores de entrada reutilizables
#
# PRINCIPIO S (SRP): Solo valida/normaliza datos que llegan del usuario
#                    (parámetros de URL, formularios). Sin acceso a BD.
# =============================================================================

from datetime import datetime
from typing import Optional


def fecha_valida(valor: Optional[str], por_defecto: Optional[str] = None) -> Optional[str]:
    """
    Comprueba que `valor` sea una fecha en formato AAAA-MM-DD (ISO).

    Evita que un texto inválido (p. ej. '2026-13-99' o un intento de
    inyección) llegue a la consulta SQL y provoque un error 500.

    Args:
        valor: La cadena recibida (normalmente de request.args).
        por_defecto: Qué devolver si `valor` está vacío o no es una fecha válida.

    Returns:
        La fecha normalizada 'AAAA-MM-DD' si es válida; si no, `por_defecto`.
    """
    if not valor:
        return por_defecto
    try:
        return datetime.strptime(valor.strip(), '%Y-%m-%d').strftime('%Y-%m-%d')
    except (ValueError, TypeError, AttributeError):
        return por_defecto
