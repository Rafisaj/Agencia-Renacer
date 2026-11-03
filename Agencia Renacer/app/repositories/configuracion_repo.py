# =============================================================================
# app/repositories/configuracion_repo.py - Repositorio de Configuración Empresa
#
# PRINCIPIO S (SRP): Solo ejecuta SQL contra la tabla Configuracion_Empresa.
# PRINCIPIO D (DIP): Recibe el cursor pyodbc inyectado.
# =============================================================================

import logging
from typing import Optional, Dict, Any
import pyodbc

logger = logging.getLogger(__name__)


class ConfiguracionRepository:
    """Repositorio de acceso a datos para la tabla Configuracion_Empresa."""

    def __init__(self, cursor: pyodbc.Cursor):
        self._cursor = cursor

    # -------------------------------------------------------------------------
    # LECTURA
    # -------------------------------------------------------------------------

    def obtener_configuracion(self) -> Optional[Dict[str, Any]]:
        """
        Obtiene la configuración de la empresa (fila única).

        Returns:
            dict con todos los campos, o None si la tabla está vacía.
        """
        sql = """
            SELECT
                id_config,
                razon_social,
                nombre_comercial,
                ruc,
                direccion_matriz,
                telefono,
                email,
                actividad_economica,
                logo_path,
                serie_factura,
                correlativo_actual,
                fecha_inicio_actividades
            FROM Configuracion_Empresa
        """
        self._cursor.execute(sql)
        row = self._cursor.fetchone()
        if not row:
            return None
        columns = [col[0] for col in self._cursor.description]
        return dict(zip(columns, row))

    # -------------------------------------------------------------------------
    # ESCRITURA
    # -------------------------------------------------------------------------

    def actualizar_configuracion(self, datos: Dict[str, Any]) -> bool:
        """
        Actualiza los datos de la empresa.
        El campo correlativo_actual NO se modifica desde aquí (protegido).

        Args:
            datos: Diccionario con los campos a actualizar.

        Returns:
            True si se actualizó al menos una fila.
        """
        sql = """
            UPDATE Configuracion_Empresa
            SET
                razon_social            = ?,
                nombre_comercial        = ?,
                ruc                     = ?,
                direccion_matriz        = ?,
                telefono                = ?,
                email                   = ?,
                actividad_economica     = ?,
                serie_factura           = ?,
                fecha_inicio_actividades= ?
            WHERE id_config = ?
        """
        self._cursor.execute(sql, (
            datos.get('razon_social', '').strip(),
            datos.get('nombre_comercial', '').strip(),
            datos.get('ruc', '').strip(),
            datos.get('direccion_matriz', '').strip() or None,
            datos.get('telefono', '').strip() or None,
            datos.get('email', '').strip() or None,
            datos.get('actividad_economica', '').strip() or None,
            datos.get('serie_factura', 'B-001').strip(),
            datos.get('fecha_inicio_actividades') or None,
            datos.get('id_config', 1),
        ))
        afectados = self._cursor.rowcount
        logger.info(f"Configuración empresa actualizada ({afectados} filas).")
        return afectados > 0

    def actualizar_logo(self, logo_path: str) -> bool:
        """
        Actualiza solo el campo logo_path de la configuración.

        Args:
            logo_path: Ruta relativa del logo guardado (ej: /static/img/logos/uuid.png).

        Returns:
            True si la actualización fue exitosa.
        """
        sql = "UPDATE Configuracion_Empresa SET logo_path = ? WHERE id_config = 1"
        self._cursor.execute(sql, (logo_path,))
        afectados = self._cursor.rowcount
        logger.info(f"Logo empresa actualizado: {logo_path}")
        return afectados > 0
