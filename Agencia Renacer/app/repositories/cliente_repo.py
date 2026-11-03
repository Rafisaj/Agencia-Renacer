# =============================================================================
# app/repositories/cliente_repo.py - Repositorio de Clientes
#
# PRINCIPIO S (SRP): Solo ejecuta sentencias SQL para la tabla Cliente.
# PRINCIPIO D (DIP): Recibe el cursor pyodbc inyectado.
# =============================================================================

import logging
from typing import Optional, List, Dict, Any
import pyodbc

logger = logging.getLogger(__name__)


class ClienteRepository:
    """Repositorio de acceso a datos para la tabla Cliente en SQL Server."""

    def __init__(self, cursor: pyodbc.Cursor):
        self._cursor = cursor

    # -------------------------------------------------------------------------
    # LECTURAS (SELECT)
    # -------------------------------------------------------------------------

    def obtener_todos(self, solo_activos: bool = True) -> List[Dict[str, Any]]:
        """Retorna todos los clientes según el filtro de activos."""
        return self.obtener_clientes(estado=1 if solo_activos else None)

    def obtener_clientes(self, estado: Optional[int] = 1) -> List[Dict[str, Any]]:
        """Retorna la lista de clientes con opción de filtrar por estado."""
        sql = """
            SELECT 
                id_cliente,
                nombre_comercial,
                nombre_contacto,
                ruc_cedula,
                telefono,
                direccion,
                saldo_dinero,
                saldo_envases,
                limite_credito_dinero,
                limite_credito_envases,
                estado,
                fecha_registro
            FROM Cliente
            WHERE 1=1
        """
        params = []
        if estado is not None:
            sql += " AND estado = ?"
            params.append(estado)

        sql += " ORDER BY nombre_comercial ASC"

        self._cursor.execute(sql, tuple(params))
        columns = [col[0] for col in self._cursor.description]
        return [dict(zip(columns, row)) for row in self._cursor.fetchall()]

    def obtener_cliente_por_id(self, id_cliente: int) -> Optional[Dict[str, Any]]:
        """Retorna un cliente específico por su ID."""
        sql = """
            SELECT 
                id_cliente,
                nombre_comercial,
                nombre_contacto,
                ruc_cedula,
                telefono,
                direccion,
                saldo_dinero,
                saldo_envases,
                limite_credito_dinero,
                limite_credito_envases,
                estado,
                fecha_registro
            FROM Cliente
            WHERE id_cliente = ?
        """
        self._cursor.execute(sql, (id_cliente,))
        row = self._cursor.fetchone()
        if not row:
            return None
        columns = [col[0] for col in self._cursor.description]
        return dict(zip(columns, row))

    def obtener_por_id(self, id_cliente: int) -> Optional[Dict[str, Any]]:
        """Alias compatible con VentaService."""
        return self.obtener_cliente_por_id(id_cliente)

    def obtener_cliente_por_ruc(
        self,
        ruc_cedula: str,
        excluir_id: Optional[int] = None
    ) -> Optional[Dict[str, Any]]:
        """Busca un cliente por su número RUC o Cédula."""
        sql = "SELECT id_cliente, nombre_comercial, ruc_cedula FROM Cliente WHERE ruc_cedula = ?"
        params = [ruc_cedula.strip()]

        if excluir_id is not None:
            sql += " AND id_cliente != ?"
            params.append(excluir_id)

        self._cursor.execute(sql, tuple(params))
        row = self._cursor.fetchone()
        if not row:
            return None
        columns = [col[0] for col in self._cursor.description]
        return dict(zip(columns, row))

    def contar_activos(self) -> int:
        """Retorna el número de clientes activos (para dashboard/estadísticas)."""
        self._cursor.execute("SELECT COUNT(1) FROM Cliente WHERE estado = 1")
        row = self._cursor.fetchone()
        return row[0] if row else 0

    def obtener_historial_movimientos_cliente(
        self,
        id_cliente: int,
        limite: int = 10
    ) -> List[Dict[str, Any]]:
        """
        Obtiene las últimas transacciones y ventas asociadas a este cliente.
        Incluye número de factura, total pagado y envases operados.
        """
        sql = """
            SELECT TOP (?)
                m.id_movimiento,
                m.fecha_hora,
                m.tipo_movimiento,
                m.estado AS estado_movimiento,
                f.numero_factura,
                f.total AS total_factura,
                f.metodo_pago,
                ISNULL(SUM(CASE WHEN dm.tipo_operacion = 'ENTREGA' THEN dm.cantidad ELSE 0 END), 0) AS envases_entregados,
                ISNULL(SUM(CASE WHEN dm.tipo_operacion = 'RECOLECCION' THEN dm.cantidad ELSE 0 END), 0) AS envases_recolectados
            FROM Movimiento m
            LEFT JOIN Factura f ON f.id_movimiento = m.id_movimiento
            LEFT JOIN Detalle_Movimiento dm ON dm.id_movimiento = m.id_movimiento
            WHERE m.id_cliente = ?
            GROUP BY 
                m.id_movimiento, m.fecha_hora, m.tipo_movimiento, 
                m.estado, f.numero_factura, f.total, f.metodo_pago
            ORDER BY m.fecha_hora DESC
        """
        self._cursor.execute(sql, (limite, id_cliente))
        columns = [col[0] for col in self._cursor.description]
        return [dict(zip(columns, row)) for row in self._cursor.fetchall()]

    # -------------------------------------------------------------------------
    # ESCRITURAS (INSERT / UPDATE)
    # -------------------------------------------------------------------------

    def crear_cliente(self, datos: Dict[str, Any]) -> int:
        """Inserta un nuevo cliente y retorna el ID asignado."""
        sql = """
            INSERT INTO Cliente (
                nombre_comercial,
                nombre_contacto,
                ruc_cedula,
                telefono,
                direccion,
                saldo_dinero,
                saldo_envases,
                limite_credito_dinero,
                limite_credito_envases,
                estado,
                fecha_registro
            )
            OUTPUT INSERTED.id_cliente
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, GETDATE())
        """
        self._cursor.execute(
            sql,
            (
                datos['nombre_comercial'].strip(),
                datos.get('nombre_contacto'),
                datos['ruc_cedula'].strip(),
                datos.get('telefono'),
                datos.get('direccion'),
                float(datos.get('saldo_dinero', 0.0)),
                int(datos.get('saldo_envases', 0)),
                float(datos.get('limite_credito_dinero', 0.0)),
                int(datos.get('limite_credito_envases', 0)),
                1 if datos.get('estado', True) else 0,
            ),
        )
        nuevo_id = self._cursor.fetchone()[0]
        logger.info(f"Cliente #{nuevo_id} creado: {datos['nombre_comercial']}.")
        return nuevo_id

    def actualizar_cliente(self, id_cliente: int, datos: Dict[str, Any]) -> bool:
        """Actualiza la información comercial y de contacto de un cliente."""
        sql = """
            UPDATE Cliente
            SET nombre_comercial = ?,
                nombre_contacto = ?,
                ruc_cedula = ?,
                telefono = ?,
                direccion = ?,
                limite_credito_dinero = ?,
                limite_credito_envases = ?,
                estado = ?
            WHERE id_cliente = ?
        """
        self._cursor.execute(
            sql,
            (
                datos['nombre_comercial'].strip(),
                datos.get('nombre_contacto'),
                datos['ruc_cedula'].strip(),
                datos.get('telefono'),
                datos.get('direccion'),
                float(datos.get('limite_credito_dinero', 0.0)),
                int(datos.get('limite_credito_envases', 0)),
                1 if datos.get('estado', True) else 0,
                id_cliente,
            ),
        )
        afectados = self._cursor.rowcount
        logger.info(f"Cliente #{id_cliente} actualizado ({afectados} filas).")
        return afectados > 0

    def eliminar_cliente(self, id_cliente: int) -> bool:
        """Realiza borrado lógico cambiando estado a 0 (Inactivo)."""
        sql = "UPDATE Cliente SET estado = 0 WHERE id_cliente = ?"
        self._cursor.execute(sql, (id_cliente,))
        afectados = self._cursor.rowcount
        logger.info(f"Cliente #{id_cliente} desactivado (borrado lógico).")
        return afectados > 0

    def actualizar_saldos(
        self,
        id_cliente: int,
        delta_envases: int,
        delta_dinero: float,
    ) -> None:
        """
        Actualiza los saldos del cliente de forma atómica.
        delta_envases > 0 => Cliente debe más envases prestados.
        delta_envases < 0 => Cliente devolvió envases.
        """
        sql = """
            UPDATE Cliente
            SET saldo_envases = saldo_envases + ?,
                saldo_dinero  = saldo_dinero  + ?
            WHERE id_cliente = ?
        """
        self._cursor.execute(sql, (delta_envases, delta_dinero, id_cliente))
        logger.info(
            f"Cliente #{id_cliente} | ΔEnvases: {delta_envases:+} | ΔDinero: {delta_dinero:+}"
        )

    def obtener_envases_pendientes_por_producto(self, id_cliente: int) -> List[Dict[str, Any]]:
        """
        Retorna la lista de productos/envases específicos que el cliente
        tiene actualmente pendientes de retornar (entregas menos recolecciones).
        Si existe un saldo global que no proviene de movimientos detallados (ej: saldo inicial),
        se complementa con el producto de envase vacío retornable para que el usuario pueda seleccionarlo.
        """
        self._cursor.execute("SELECT saldo_envases FROM Cliente WHERE id_cliente = ?", (id_cliente,))
        row_cli = self._cursor.fetchone()
        if not row_cli:
            return []

        saldo_global = int(row_cli[0] or 0)
        if saldo_global <= 0:
            return []

        # 1. Obtener balance neto por producto desde Detalle_Movimiento
        sql = """
            SELECT 
                p.id_producto,
                p.codigo,
                p.nombre,
                c.nombre AS categoria_nombre,
                CAST(p.valor_garantia_envase AS FLOAT) AS valor_garantia_envase,
                CAST(p.precio_venta AS FLOAT) AS precio_venta,
                CAST(SUM(CASE WHEN dm.tipo_operacion = 'ENTREGA' THEN dm.cantidad ELSE -dm.cantidad END) AS INT) AS cantidad_pendiente
            FROM Detalle_Movimiento dm
            INNER JOIN Movimiento m ON dm.id_movimiento = m.id_movimiento
            INNER JOIN Producto p ON dm.id_producto = p.id_producto
            INNER JOIN Categoria c ON p.id_categoria = c.id_categoria
            WHERE m.id_cliente = ?
              AND m.estado = 'COMPLETADO'
              AND (
                  p.valor_garantia_envase > 0 
                  OR LOWER(c.nombre) LIKE '%envase%' 
                  OR LOWER(c.nombre) LIKE '%retornable%'
                  OR LOWER(p.nombre) LIKE '%retornable%'
                  OR LOWER(c.nombre) LIKE '%caj%'
              )
            GROUP BY p.id_producto, p.codigo, p.nombre, c.nombre, p.valor_garantia_envase, p.precio_venta
            HAVING SUM(CASE WHEN dm.tipo_operacion = 'ENTREGA' THEN dm.cantidad ELSE -dm.cantidad END) > 0
            ORDER BY cantidad_pendiente DESC, p.nombre ASC
        """
        self._cursor.execute(sql, (id_cliente,))
        columns = [col[0] for col in self._cursor.description]
        pendientes = [dict(zip(columns, r)) for r in self._cursor.fetchall()]

        # Normalizar tipos para JSON
        for item in pendientes:
            item['id_producto'] = int(item['id_producto'])
            item['cantidad_pendiente'] = int(item['cantidad_pendiente'])
            item['valor_garantia_envase'] = float(item['valor_garantia_envase'] or 0.0)
            item['precio_venta'] = float(item['precio_venta'] or 0.0)

        # Ajustar si el total de movimientos supera el saldo global registrado
        total_especifico = sum(item['cantidad_pendiente'] for item in pendientes)
        if total_especifico > saldo_global and total_especifico > 0:
            factor = saldo_global / total_especifico
            for item in pendientes:
                item['cantidad_pendiente'] = max(1, round(item['cantidad_pendiente'] * factor))

        remanente = saldo_global - sum(item['cantidad_pendiente'] for item in pendientes)

        # 2. Si hay saldo global que no está en movimientos detallados (saldo inicial)
        if remanente > 0:
            sql_env = """
                SELECT TOP 1
                    p.id_producto,
                    p.codigo,
                    p.nombre,
                    c.nombre AS categoria_nombre,
                    CAST(p.valor_garantia_envase AS FLOAT) AS valor_garantia_envase,
                    CAST(p.precio_venta AS FLOAT) AS precio_venta
                FROM Producto p
                INNER JOIN Categoria c ON p.id_categoria = c.id_categoria
                WHERE LOWER(c.nombre) LIKE '%envase%' OR LOWER(p.nombre) LIKE '%envase vac%'
                ORDER BY p.id_producto ASC
            """
            self._cursor.execute(sql_env)
            row_env = self._cursor.fetchone()
            if row_env:
                env_dict = dict(zip([col[0] for col in self._cursor.description], row_env))
                env_dict['id_producto'] = int(env_dict['id_producto'])
                env_dict['valor_garantia_envase'] = float(env_dict['valor_garantia_envase'] or 0.0)
                env_dict['precio_venta'] = float(env_dict['precio_venta'] or 0.0)
                encontrado = False
                for item in pendientes:
                    if item['id_producto'] == env_dict['id_producto']:
                        item['cantidad_pendiente'] += remanente
                        encontrado = True
                        break
                if not encontrado:
                    env_dict['cantidad_pendiente'] = remanente
                    pendientes.append(env_dict)
            elif not pendientes:
                sql_any = """
                    SELECT TOP 1
                        p.id_producto, p.codigo, p.nombre, c.nombre AS categoria_nombre,
                        CAST(p.valor_garantia_envase AS FLOAT) AS valor_garantia_envase,
                        CAST(p.precio_venta AS FLOAT) AS precio_venta
                    FROM Producto p
                    INNER JOIN Categoria c ON p.id_categoria = c.id_categoria
                    WHERE p.valor_garantia_envase > 0
                    ORDER BY p.id_producto ASC
                """
                self._cursor.execute(sql_any)
                row_any = self._cursor.fetchone()
                if row_any:
                    any_dict = dict(zip([col[0] for col in self._cursor.description], row_any))
                    any_dict['id_producto'] = int(any_dict['id_producto'])
                    any_dict['cantidad_pendiente'] = remanente
                    any_dict['valor_garantia_envase'] = float(any_dict['valor_garantia_envase'] or 0.0)
                    any_dict['precio_venta'] = float(any_dict['precio_venta'] or 0.0)
                    pendientes.append(any_dict)

        return pendientes

    # -------------------------------------------------------------------------
    # ABONOS / PAGOS DE CLIENTES (tabla Pago_Cliente)
    # -------------------------------------------------------------------------

    def descontar_saldo_dinero(self, id_cliente: int, monto) -> bool:
        """
        Resta `monto` de la deuda del cliente de forma atómica.
        Solo se aplica si la deuda actual alcanza (no permite saldo negativo).
        Retorna True si se aplicó.
        """
        sql = """
            UPDATE Cliente
            SET saldo_dinero = saldo_dinero - ?
            WHERE id_cliente = ? AND saldo_dinero >= ?
        """
        self._cursor.execute(sql, (monto, id_cliente, monto))
        return self._cursor.rowcount == 1

    def registrar_pago(
        self,
        id_cliente: int,
        id_usuario: int,
        monto,
        metodo_pago: str,
        observacion: Optional[str] = None,
    ) -> int:
        """Inserta un abono en Pago_Cliente y retorna su id."""
        sql = """
            INSERT INTO Pago_Cliente (id_cliente, id_usuario, monto, metodo_pago, observacion)
            OUTPUT INSERTED.id_pago
            VALUES (?, ?, ?, ?, ?)
        """
        self._cursor.execute(sql, (id_cliente, id_usuario, monto, metodo_pago, observacion))
        return int(self._cursor.fetchone()[0])

    def obtener_pagos_cliente(self, id_cliente: int, limite: int = 10) -> List[Dict[str, Any]]:
        """Últimos abonos registrados para el cliente."""
        sql = """
            SELECT TOP (?)
                pc.id_pago, pc.fecha_hora, pc.monto, pc.metodo_pago, pc.observacion,
                u.nombre_completo AS usuario_nombre
            FROM Pago_Cliente pc
            INNER JOIN Usuario u ON u.id_usuario = pc.id_usuario
            WHERE pc.id_cliente = ?
            ORDER BY pc.fecha_hora DESC
        """
        self._cursor.execute(sql, (limite, id_cliente))
        columns = [col[0] for col in self._cursor.description]
        return [dict(zip(columns, row)) for row in self._cursor.fetchall()]
