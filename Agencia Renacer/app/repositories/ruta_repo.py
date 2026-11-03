# =============================================================================
# app/repositories/ruta_repo.py - Repositorio de Rutas del Chofer (FASE 7)
#
# PRINCIPIO S (SRP): Solo ejecuta sentencias SQL para Ruta_Diaria y Detalle_Ruta.
# PRINCIPIO D (DIP): Recibe el cursor activo inyectado por el servicio.
# =============================================================================

import logging
from datetime import date, datetime
from typing import Optional, List, Dict, Any
import pyodbc

logger = logging.getLogger(__name__)


class RutaRepository:
    """Repositorio de acceso a datos para el módulo de rutas del chofer."""

    def __init__(self, cursor: pyodbc.Cursor):
        self._cursor = cursor

    # -------------------------------------------------------------------------
    # RUTA_DIARIA — ESCRITURAS
    # -------------------------------------------------------------------------

    def iniciar_ruta(self, id_chofer: int, id_vehiculo: int, fecha: date) -> int:
        """
        Inserta una nueva ruta en estado ACTIVA y retorna el id_ruta generado.
        """
        sql = """
            INSERT INTO Ruta_Diaria (id_chofer, id_vehiculo, fecha, hora_inicio, estado)
            OUTPUT INSERTED.id_ruta
            VALUES (?, ?, ?, CAST(GETDATE() AS TIME), 'ACTIVA')
        """
        self._cursor.execute(sql, (id_chofer, id_vehiculo, fecha))
        id_ruta = self._cursor.fetchone()[0]
        logger.info(f"Ruta #{id_ruta} iniciada para chofer #{id_chofer} en fecha {fecha}.")
        return id_ruta

    def registrar_entrega_en_ruta(
        self,
        id_ruta: int,
        id_movimiento: int,
        id_cliente: int,
        monto_cobrado: float
    ) -> int:
        """Inserta un detalle de entrega vinculando ruta con movimiento transaccional."""
        sql = """
            INSERT INTO Detalle_Ruta (id_ruta, id_movimiento, id_cliente, fecha_hora, monto_cobrado)
            OUTPUT INSERTED.id_detalle_ruta
            VALUES (?, ?, ?, GETDATE(), ?)
        """
        self._cursor.execute(sql, (id_ruta, id_movimiento, id_cliente, monto_cobrado))
        id_detalle = self._cursor.fetchone()[0]
        logger.info(f"Detalle de entrega #{id_detalle} registrado en ruta #{id_ruta}.")
        return id_detalle

    def cerrar_ruta(
        self,
        id_ruta: int,
        total_entregas: int,
        total_recaudado: float,
        total_envases_recogidos: int
    ) -> bool:
        """Actualiza la ruta a estado CERRADA con sus totales del día."""
        sql = """
            UPDATE Ruta_Diaria
            SET
                estado                  = 'CERRADA',
                hora_cierre             = CAST(GETDATE() AS TIME),
                total_entregas          = ?,
                total_recaudado         = ?,
                total_envases_recogidos = ?
            WHERE id_ruta = ? AND estado = 'ACTIVA'
        """
        self._cursor.execute(sql, (total_entregas, total_recaudado, total_envases_recogidos, id_ruta))
        filas_afectadas = self._cursor.rowcount
        if filas_afectadas > 0:
            logger.info(f"Ruta #{id_ruta} cerrada exitosamente.")
        else:
            logger.warning(f"No se pudo cerrar ruta #{id_ruta}: no encontrada o ya estaba cerrada.")
        return filas_afectadas > 0

    # -------------------------------------------------------------------------
    # RUTA_DIARIA — LECTURAS
    # -------------------------------------------------------------------------

    def obtener_ruta_activa(self, id_chofer: int, fecha: date) -> Optional[Dict[str, Any]]:
        """
        Retorna la ruta ACTIVA del chofer para la fecha dada, o None si no existe.
        Garantiza aislamiento: filtra siempre por id_chofer.
        """
        sql = """
            SELECT
                rd.id_ruta,
                rd.id_chofer,
                rd.id_vehiculo,
                rd.fecha,
                rd.hora_inicio,
                rd.hora_cierre,
                rd.estado,
                rd.total_entregas,
                rd.total_recaudado,
                rd.total_envases_recogidos,
                v.placa        AS vehiculo_placa,
                v.marca        AS vehiculo_marca,
                v.modelo       AS vehiculo_modelo,
                v.capacidad_cajas
            FROM Ruta_Diaria rd
            INNER JOIN Vehiculo v ON rd.id_vehiculo = v.id_vehiculo
            WHERE rd.id_chofer = ?
              AND rd.fecha = ?
              AND rd.estado = 'ACTIVA'
        """
        self._cursor.execute(sql, (id_chofer, fecha))
        cols = [col[0] for col in self._cursor.description]
        row = self._cursor.fetchone()
        return dict(zip(cols, row)) if row else None

    def obtener_ruta_por_id(self, id_ruta: int, id_chofer: int) -> Optional[Dict[str, Any]]:
        """Retorna una ruta específica verificando que pertenece al chofer (aislamiento)."""
        sql = """
            SELECT
                rd.id_ruta, rd.id_chofer, rd.id_vehiculo, rd.fecha,
                rd.hora_inicio, rd.hora_cierre, rd.estado,
                rd.total_entregas, rd.total_recaudado, rd.total_envases_recogidos,
                v.placa AS vehiculo_placa, v.marca AS vehiculo_marca, v.modelo AS vehiculo_modelo
            FROM Ruta_Diaria rd
            INNER JOIN Vehiculo v ON rd.id_vehiculo = v.id_vehiculo
            WHERE rd.id_ruta = ? AND rd.id_chofer = ?
        """
        self._cursor.execute(sql, (id_ruta, id_chofer))
        cols = [col[0] for col in self._cursor.description]
        row = self._cursor.fetchone()
        return dict(zip(cols, row)) if row else None

    def obtener_historial_rutas_chofer(self, id_chofer: int) -> List[Dict[str, Any]]:
        """
        Retorna el historial de rutas CERRADAS del chofer ordenado por fecha DESC.
        Garantiza aislamiento total: solo sus propias rutas.
        """
        sql = """
            SELECT
                rd.id_ruta,
                rd.fecha,
                rd.hora_inicio,
                rd.hora_cierre,
                rd.estado,
                rd.total_entregas,
                rd.total_recaudado,
                rd.total_envases_recogidos,
                v.placa  AS vehiculo_placa,
                v.marca  AS vehiculo_marca,
                v.modelo AS vehiculo_modelo
            FROM Ruta_Diaria rd
            INNER JOIN Vehiculo v ON rd.id_vehiculo = v.id_vehiculo
            WHERE rd.id_chofer = ?
            ORDER BY rd.fecha DESC
        """
        self._cursor.execute(sql, (id_chofer,))
        cols = [col[0] for col in self._cursor.description]
        return [dict(zip(cols, row)) for row in self._cursor.fetchall()]

    def obtener_entregas_de_ruta(self, id_ruta: int, id_chofer: int) -> List[Dict[str, Any]]:
        """
        Retorna todos los Detalle_Ruta de una ruta, verificando que el chofer sea el dueño.
        Incluye en cada entrega la lista 'detalles' con los productos entregados/recolectados.
        """
        sql = """
            SELECT
                dr.id_detalle_ruta,
                dr.id_ruta,
                dr.id_movimiento,
                dr.id_cliente,
                dr.fecha_hora,
                dr.monto_cobrado,
                c.nombre_comercial AS cliente_nombre,
                c.direccion        AS cliente_direccion
            FROM Detalle_Ruta dr
            INNER JOIN Ruta_Diaria rd ON dr.id_ruta = rd.id_ruta
            INNER JOIN Cliente      c  ON dr.id_cliente = c.id_cliente
            WHERE dr.id_ruta = ? AND rd.id_chofer = ?
            ORDER BY dr.fecha_hora ASC
        """
        self._cursor.execute(sql, (id_ruta, id_chofer))
        cols = [col[0] for col in self._cursor.description]
        entregas = [dict(zip(cols, row)) for row in self._cursor.fetchall()]

        # Cargar líneas de productos para cada entrega
        sql_detalles = """
            SELECT
                dm.id_detalle,
                dm.tipo_operacion,
                dm.cantidad,
                dm.precio_unitario,
                dm.subtotal,
                p.nombre AS producto_nombre,
                p.codigo AS producto_codigo
            FROM Detalle_Movimiento dm
            INNER JOIN Producto p ON dm.id_producto = p.id_producto
            WHERE dm.id_movimiento = ?
            ORDER BY dm.id_detalle ASC
        """
        for entrega in entregas:
            self._cursor.execute(sql_detalles, (entrega['id_movimiento'],))
            det_cols = [col[0] for col in self._cursor.description]
            entrega['detalles'] = [dict(zip(det_cols, r)) for r in self._cursor.fetchall()]

        return entregas

