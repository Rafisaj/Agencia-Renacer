# =============================================================================
# app/repositories/vehiculo_repo.py - Repositorio de Vehículos
#
# PRINCIPIO S (SRP): Solo ejecuta sentencias SQL para la tabla Vehiculo.
# PRINCIPIO D (DIP): Recibe el cursor pyodbc inyectado.
# =============================================================================

import logging
from typing import Optional, List, Dict, Any
import pyodbc

from app.models.vehiculo import Vehiculo

logger = logging.getLogger(__name__)


class VehiculoRepository:
    """Repositorio de acceso a datos para la tabla Vehiculo en SQL Server."""

    def __init__(self, cursor: pyodbc.Cursor):
        self._cursor = cursor

    # -------------------------------------------------------------------------
    # LECTURAS
    # -------------------------------------------------------------------------

    def obtener_todos(self, solo_activos: bool = False) -> List[Vehiculo]:
        """
        Retorna la lista de vehículos con estadísticas de rutas y ventas asociadas.
        """
        sql = """
            SELECT 
                v.id_vehiculo,
                v.placa,
                v.marca,
                v.modelo,
                v.capacidad_cajas,
                v.estado,
                ISNULL((SELECT COUNT(1) FROM Ruta_Diaria r WHERE r.id_vehiculo = v.id_vehiculo), 0) AS total_rutas,
                ISNULL((SELECT COUNT(1) FROM Movimiento m WHERE m.id_vehiculo = v.id_vehiculo), 0) AS total_ventas
            FROM Vehiculo v
        """
        params = []
        if solo_activos:
            sql += " WHERE v.estado IN ('DISPONIBLE', 'ACTIVO', 'EN_RUTA', 'MANTENIMIENTO')"

        sql += " ORDER BY v.id_vehiculo ASC"

        self._cursor.execute(sql, params)
        cols = [c[0].lower() for c in self._cursor.description]
        return [Vehiculo.from_row(dict(zip(cols, row))) for row in self._cursor.fetchall()]

    def obtener_por_id(self, id_vehiculo: int) -> Optional[Vehiculo]:
        """Obtiene un vehículo específico por su identificador primario."""
        sql = """
            SELECT 
                v.id_vehiculo,
                v.placa,
                v.marca,
                v.modelo,
                v.capacidad_cajas,
                v.estado,
                ISNULL((SELECT COUNT(1) FROM Ruta_Diaria r WHERE r.id_vehiculo = v.id_vehiculo), 0) AS total_rutas,
                ISNULL((SELECT COUNT(1) FROM Movimiento m WHERE m.id_vehiculo = v.id_vehiculo), 0) AS total_ventas
            FROM Vehiculo v
            WHERE v.id_vehiculo = ?
        """
        self._cursor.execute(sql, (id_vehiculo,))
        row = self._cursor.fetchone()
        if not row:
            return None
        cols = [c[0].lower() for c in self._cursor.description]
        return Vehiculo.from_row(dict(zip(cols, row)))

    def obtener_por_placa(self, placa: str, excluir_id: Optional[int] = None) -> Optional[Vehiculo]:
        """Busca un vehículo por su placa de circulación."""
        sql = "SELECT id_vehiculo, placa, marca, modelo, capacidad_cajas, estado FROM Vehiculo WHERE UPPER(placa) = UPPER(?)"
        params = [placa]
        if excluir_id:
            sql += " AND id_vehiculo != ?"
            params.append(excluir_id)

        self._cursor.execute(sql, tuple(params))
        row = self._cursor.fetchone()
        if not row:
            return None
        cols = [c[0].lower() for c in self._cursor.description]
        return Vehiculo.from_row(dict(zip(cols, row)))

    def existe_placa(self, placa: str, excluir_id: Optional[int] = None) -> bool:
        """Verifica si ya existe un vehículo con la misma placa."""
        return self.obtener_por_placa(placa, excluir_id) is not None

    def contar_usos(self, id_vehiculo: int) -> Dict[str, int]:
        """Cuenta cuántas rutas y ventas están vinculadas a este vehículo."""
        sql = """
            SELECT 
                (SELECT COUNT(1) FROM Ruta_Diaria WHERE id_vehiculo = ?) AS total_rutas,
                (SELECT COUNT(1) FROM Movimiento WHERE id_vehiculo = ?) AS total_ventas
        """
        self._cursor.execute(sql, (id_vehiculo, id_vehiculo))
        row = self._cursor.fetchone()
        if not row:
            return {'total_rutas': 0, 'total_ventas': 0}
        return {'total_rutas': int(row[0] or 0), 'total_ventas': int(row[1] or 0)}

    # -------------------------------------------------------------------------
    # ESCRITURAS
    # -------------------------------------------------------------------------

    def crear(
        self,
        placa: str,
        marca: str,
        modelo: str,
        capacidad_cajas: int,
        estado: str = 'DISPONIBLE'
    ) -> int:
        """Inserta un nuevo vehículo y retorna su nuevo ID."""
        sql = """
            INSERT INTO Vehiculo (placa, marca, modelo, capacidad_cajas, estado)
            OUTPUT INSERTED.id_vehiculo
            VALUES (?, ?, ?, ?, ?)
        """
        self._cursor.execute(sql, (placa.strip().upper(), marca.strip(), modelo.strip(), capacidad_cajas, estado.strip().upper()))
        row = self._cursor.fetchone()
        return int(row[0])

    def actualizar(
        self,
        id_vehiculo: int,
        placa: str,
        marca: str,
        modelo: str,
        capacidad_cajas: int,
        estado: str
    ) -> bool:
        """Actualiza todos los campos de un vehículo."""
        sql = """
            UPDATE Vehiculo
            SET placa = ?,
                marca = ?,
                modelo = ?,
                capacidad_cajas = ?,
                estado = ?
            WHERE id_vehiculo = ?
        """
        self._cursor.execute(
            sql,
            (placa.strip().upper(), marca.strip(), modelo.strip(), capacidad_cajas, estado.strip().upper(), id_vehiculo)
        )
        return self._cursor.rowcount > 0

    def cambiar_estado(self, id_vehiculo: int, nuevo_estado: str) -> bool:
        """Actualiza el estado operativo de un vehículo."""
        sql = "UPDATE Vehiculo SET estado = ? WHERE id_vehiculo = ?"
        self._cursor.execute(sql, (nuevo_estado.strip().upper(), id_vehiculo))
        return self._cursor.rowcount > 0

    def eliminar(self, id_vehiculo: int) -> bool:
        """Elimina físicamente el vehículo de la base de datos."""
        sql = "DELETE FROM Vehiculo WHERE id_vehiculo = ?"
        self._cursor.execute(sql, (id_vehiculo,))
        return self._cursor.rowcount > 0
