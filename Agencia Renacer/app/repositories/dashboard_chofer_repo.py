# =============================================================================
# app/repositories/dashboard_chofer_repo.py - Repositorio Dashboard del Chofer (FASE 7)
#
# PRINCIPIO S (SRP): Solo ejecuta consultas de métricas y datos del vehículo
#                    filtradas exclusivamente por el id_chofer en sesión.
# =============================================================================

import logging
from datetime import date
from typing import Optional, Dict, Any
import pyodbc

logger = logging.getLogger(__name__)


class DashboardChoferRepository:
    """Repositorio de métricas y datos de contexto para el dashboard del chofer."""

    def __init__(self, cursor: pyodbc.Cursor):
        self._cursor = cursor

    def obtener_metricas_dia(self, id_chofer: int, fecha: date) -> Dict[str, Any]:
        """
        Retorna los KPIs del día actual del chofer:
        - Número de entregas completadas.
        - Total recaudado (efectivo/crédito).
        - Total envases recolectados.
        Datos extraídos de su ruta activa o cerrada del día.
        """
        sql = """
            SELECT
                ISNULL(rd.total_entregas,          0)    AS entregas_hoy,
                ISNULL(rd.total_recaudado,         0.00) AS recaudado_hoy,
                ISNULL(rd.total_envases_recogidos, 0)    AS envases_hoy,
                rd.estado                                 AS estado_ruta,
                rd.id_ruta,
                rd.hora_inicio
            FROM Ruta_Diaria rd
            WHERE rd.id_chofer = ?
              AND rd.fecha = ?
        """
        self._cursor.execute(sql, (id_chofer, fecha))
        cols = [col[0] for col in self._cursor.description]
        row = self._cursor.fetchone()

        if row:
            return dict(zip(cols, row))

        # Sin ruta del día → métricas en cero
        return {
            'entregas_hoy':   0,
            'recaudado_hoy':  0.00,
            'envases_hoy':    0,
            'estado_ruta':    None,
            'id_ruta':        None,
            'hora_inicio':    None,
        }

    def obtener_vehiculo_asignado(self, id_chofer: int) -> Optional[Dict[str, Any]]:
        """
        Retorna el vehículo asignado al usuario chofer (basado en el último movimiento
        o en la ruta activa del día). Prioriza la ruta activa de hoy.
        """
        # Primero busca la ruta de hoy para el vehículo activo
        sql = """
            SELECT TOP 1
                v.id_vehiculo,
                v.placa  AS vehiculo_placa,
                v.marca  AS vehiculo_marca,
                v.modelo AS vehiculo_modelo,
                v.capacidad_cajas,
                v.estado AS vehiculo_estado
            FROM Ruta_Diaria rd
            INNER JOIN Vehiculo v ON rd.id_vehiculo = v.id_vehiculo
            WHERE rd.id_chofer = ?
              AND rd.fecha = CAST(GETDATE() AS DATE)
            ORDER BY rd.id_ruta DESC
        """
        self._cursor.execute(sql, (id_chofer,))
        cols = [col[0] for col in self._cursor.description]
        row = self._cursor.fetchone()
        if row:
            return dict(zip(cols, row))

        # Fallback: último movimiento con vehículo de este chofer
        sql_fallback = """
            SELECT TOP 1
                v.id_vehiculo,
                v.placa  AS vehiculo_placa,
                v.marca  AS vehiculo_marca,
                v.modelo AS vehiculo_modelo,
                v.capacidad_cajas,
                v.estado AS vehiculo_estado
            FROM Movimiento m
            INNER JOIN Vehiculo v ON m.id_vehiculo = v.id_vehiculo
            WHERE m.id_usuario = ?
              AND m.id_vehiculo IS NOT NULL
            ORDER BY m.fecha_hora DESC
        """
        self._cursor.execute(sql_fallback, (id_chofer,))
        cols = [col[0] for col in self._cursor.description]
        row = self._cursor.fetchone()
        return dict(zip(cols, row)) if row else None

    def obtener_resumen_semana(self, id_chofer: int) -> Dict[str, Any]:
        """
        Retorna un resumen de los últimos 7 días del chofer (solo sus datos).
        """
        sql = """
            SELECT
                COUNT(*)                    AS rutas_semana,
                ISNULL(SUM(total_entregas), 0)          AS entregas_semana,
                ISNULL(SUM(total_recaudado), 0.00)      AS recaudado_semana,
                ISNULL(SUM(total_envases_recogidos), 0) AS envases_semana
            FROM Ruta_Diaria
            WHERE id_chofer = ?
              AND fecha >= DATEADD(DAY, -6, CAST(GETDATE() AS DATE))
              AND estado = 'CERRADA'
        """
        self._cursor.execute(sql, (id_chofer,))
        cols = [col[0] for col in self._cursor.description]
        row = self._cursor.fetchone()
        return dict(zip(cols, row)) if row else {
            'rutas_semana': 0,
            'entregas_semana': 0,
            'recaudado_semana': 0.00,
            'envases_semana': 0,
        }
