# =============================================================================
# app/repositories/movimiento_repo.py - Repositorio de Movimientos y Transacciones
#
# PRINCIPIO S (SRP): Solo ejecuta sentencias SQL para Movimiento, Detalle_Movimiento,
#                    Kardex, Factura y Vehiculo.
# PRINCIPIO D (DIP): Recibe el cursor activo inyectado por el servicio.
# =============================================================================

import logging
from typing import Optional, List, Dict, Any
from datetime import datetime, timedelta
import pyodbc

logger = logging.getLogger(__name__)


class MovimientoRepository:
    """Repositorio de acceso a datos para transacciones de ventas, envases y kardex."""

    def __init__(self, cursor: pyodbc.Cursor):
        self._cursor = cursor

    # -------------------------------------------------------------------------
    # VEHÍCULOS
    # -------------------------------------------------------------------------

    def obtener_vehiculos_activos(self) -> List[Dict[str, Any]]:
        """Retorna todos los vehículos disponibles para distribución."""
        sql = """
            SELECT id_vehiculo, placa, marca, modelo, capacidad_cajas, estado
            FROM Vehiculo
            WHERE estado IN ('DISPONIBLE', 'ACTIVO', 'EN_RUTA')
            ORDER BY marca, modelo
        """
        self._cursor.execute(sql)
        columns = [col[0] for col in self._cursor.description]
        return [dict(zip(columns, row)) for row in self._cursor.fetchall()]

    # -------------------------------------------------------------------------
    # ESCRITURAS TRANSACCIONALES
    # -------------------------------------------------------------------------

    def crear_movimiento(
        self,
        id_cliente: int,
        id_usuario: int,
        id_vehiculo: Optional[int],
        tipo_movimiento: str = 'VENTA',
        estado: str = 'COMPLETADO',
        observacion: Optional[str] = None,
    ) -> int:
        """
        Inserta la cabecera del movimiento y retorna el id_movimiento generado.
        """
        sql = """
            INSERT INTO Movimiento (
                fecha_hora, id_cliente, id_usuario, id_vehiculo,
                tipo_movimiento, estado, observacion
            )
            OUTPUT INSERTED.id_movimiento
            VALUES (GETDATE(), ?, ?, ?, ?, ?, ?)
        """
        self._cursor.execute(
            sql,
            (id_cliente, id_usuario, id_vehiculo, tipo_movimiento, estado, observacion)
        )
        movimiento_id = self._cursor.fetchone()[0]
        logger.info(f"Movimiento #{movimiento_id} registrado (Tipo: {tipo_movimiento}).")
        return movimiento_id

    def crear_detalle_movimiento(
        self,
        id_movimiento: int,
        id_producto: int,
        tipo_operacion: str,
        cantidad: int,
        precio_unitario: float,
        subtotal: float
    ) -> int:
        """
        Inserta una línea de detalle para el movimiento.
        """
        sql = """
            INSERT INTO Detalle_Movimiento (
                id_movimiento, id_producto, cantidad,
                tipo_operacion, precio_unitario, subtotal
            )
            OUTPUT INSERTED.id_detalle
            VALUES (?, ?, ?, ?, ?, ?)
        """
        self._cursor.execute(
            sql,
            (id_movimiento, id_producto, cantidad, tipo_operacion, precio_unitario, subtotal)
        )
        return self._cursor.fetchone()[0]

    def crear_kardex(
        self,
        id_producto: int,
        tipo_movimiento: str,
        cantidad: int,
        stock_resultante: int,
        id_movimiento_referencia: Optional[int] = None,
        id_usuario: Optional[int] = None,
        motivo: Optional[str] = None
    ) -> int:
        """
        Inserta un registro de auditoría en la tabla Kardex.
        """
        sql = """
            INSERT INTO Kardex (
                fecha_hora, id_producto, tipo_movimiento,
                cantidad, stock_resultante, id_movimiento_referencia,
                id_usuario, motivo
            )
            OUTPUT INSERTED.id_kardex
            VALUES (GETDATE(), ?, ?, ?, ?, ?, ?, ?)
        """
        self._cursor.execute(
            sql,
            (
                id_producto,
                tipo_movimiento,
                cantidad,
                stock_resultante,
                id_movimiento_referencia,
                id_usuario,
                motivo
            )
        )
        return self._cursor.fetchone()[0]

    def crear_factura(
        self,
        id_movimiento: int,
        numero_factura: str,
        subtotal: float,
        iva_porcentaje: float,
        iva_monto: float,
        total: float,
        metodo_pago: str,
        estado: str = 'EMITIDA',
        observaciones: Optional[str] = None
    ) -> int:
        """
        Inserta el registro fiscal de la Factura (DGI).
        """
        sql = """
            INSERT INTO Factura (
                id_movimiento, numero_factura, fecha_emision,
                subtotal, iva_porcentaje, iva_monto, total,
                metodo_pago, estado, observaciones
            )
            OUTPUT INSERTED.id_factura
            VALUES (?, ?, GETDATE(), ?, ?, ?, ?, ?, ?, ?)
        """
        self._cursor.execute(
            sql,
            (
                id_movimiento,
                numero_factura,
                subtotal,
                iva_porcentaje,
                iva_monto,
                total,
                metodo_pago,
                estado,
                observaciones
            )
        )
        factura_id = self._cursor.fetchone()[0]
        logger.info(f"Factura fiscal #{numero_factura} emitida exitosamente (ID: {factura_id}).")
        return factura_id

    def actualizar_stock_producto(
        self,
        id_producto: int,
        cantidad: int,
        tipo_operacion: str
    ) -> int:
        """
        Actualiza el stock en bodega de forma atómica y retorna el stock resultante.
        - 'ENTREGA' o 'SALIDA': Resta stock (valida >= cantidad para evitar negativos).
        - 'RECOLECCION' o 'ENTRADA': Suma stock.
        """
        if tipo_operacion.upper() in ('ENTREGA', 'SALIDA'):
            sql = """
                UPDATE Producto
                SET stock_bodega = stock_bodega - ?
                OUTPUT INSERTED.stock_bodega
                WHERE id_producto = ? AND stock_bodega >= ?
            """
            self._cursor.execute(sql, (cantidad, id_producto, cantidad))
            row = self._cursor.fetchone()
            if not row:
                raise ValueError(
                    f"Stock insuficiente para el producto #{id_producto}. "
                    f"No es posible entregar {cantidad} unidades."
                )
            return row[0]
        else:
            sql = """
                UPDATE Producto
                SET stock_bodega = stock_bodega + ?
                OUTPUT INSERTED.stock_bodega
                WHERE id_producto = ?
            """
            self._cursor.execute(sql, (cantidad, id_producto))
            return self._cursor.fetchone()[0]

    def actualizar_saldo_envases_cliente(
        self,
        id_cliente: int,
        cantidad: int,
        tipo_operacion: str
    ) -> None:
        """
        Actualiza el saldo de envases retornables en posesión del cliente:
        - 'ENTREGA': Cliente recibe envases prestados (+).
        - 'RECOLECCION': Cliente devuelve envases (-).
        """
        delta = cantidad if tipo_operacion.upper() == 'ENTREGA' else -cantidad
        sql = """
            UPDATE Cliente
            SET saldo_envases = saldo_envases + ?
            WHERE id_cliente = ?
        """
        self._cursor.execute(sql, (delta, id_cliente))
        logger.debug(f"Saldo envases cliente #{id_cliente} actualizado en {delta:+}.")

    def actualizar_estado_movimiento(self, id_movimiento: int, estado: str) -> None:
        """Cambia el estado del movimiento (Ej: 'ANULADO' al anular su factura)."""
        self._cursor.execute(
            "UPDATE Movimiento SET estado = ? WHERE id_movimiento = ?",
            (estado, id_movimiento)
        )

    def actualizar_saldo_dinero_cliente(
        self,
        id_cliente: int,
        monto: float
    ) -> None:
        """
        Suma `monto` al saldo deudor del cliente.
        Positivo: venta al crédito. Negativo: abono o anulación de una venta al crédito.
        """
        sql = "UPDATE Cliente SET saldo_dinero = saldo_dinero + ? WHERE id_cliente = ?"
        self._cursor.execute(sql, (monto, id_cliente))
        logger.debug(f"Saldo dinero cliente #{id_cliente} incrementado en C$ {monto:,.2f}.")

    # -------------------------------------------------------------------------
    # LECTURAS Y CONSULTAS
    # -------------------------------------------------------------------------

    def obtener_movimiento_por_id(self, id_movimiento: int) -> Optional[Dict[str, Any]]:
        """
        Obtiene la cabecera completa del movimiento con joins a Cliente, Usuario, Vehiculo y Factura.
        """
        sql = """
            SELECT 
                m.id_movimiento,
                m.fecha_hora,
                m.id_cliente,
                m.id_usuario,
                m.id_vehiculo,
                m.tipo_movimiento,
                m.estado,
                m.observacion,
                c.nombre_comercial AS cliente_nombre,
                c.nombre_contacto AS cliente_contacto,
                c.ruc_cedula AS cliente_ruc,
                c.telefono AS cliente_telefono,
                c.direccion AS cliente_direccion,
                u.nombre_completo AS usuario_nombre,
                u.nombre_usuario,
                v.placa AS vehiculo_placa,
                v.marca AS vehiculo_marca,
                v.modelo AS vehiculo_modelo,
                f.id_factura,
                f.numero_factura,
                f.subtotal AS factura_subtotal,
                f.iva_porcentaje AS factura_iva_porcentaje,
                f.iva_monto AS factura_iva_monto,
                f.total AS factura_total,
                f.metodo_pago AS factura_metodo_pago,
                f.estado AS factura_estado
            FROM Movimiento m
            INNER JOIN Cliente c ON m.id_cliente = c.id_cliente
            INNER JOIN Usuario u ON m.id_usuario = u.id_usuario
            LEFT JOIN Vehiculo v ON m.id_vehiculo = v.id_vehiculo
            LEFT JOIN Factura f ON f.id_movimiento = m.id_movimiento
            WHERE m.id_movimiento = ?
        """
        self._cursor.execute(sql, (id_movimiento,))
        row = self._cursor.fetchone()
        if not row:
            return None
        columns = [col[0] for col in self._cursor.description]
        return dict(zip(columns, row))

    def obtener_detalles_movimiento(self, id_movimiento: int) -> List[Dict[str, Any]]:
        """
        Retorna las líneas de producto operadas en un movimiento.
        """
        sql = """
            SELECT 
                dm.id_detalle,
                dm.id_movimiento,
                dm.id_producto,
                p.codigo AS producto_codigo,
                p.nombre AS producto_nombre,
                c.nombre AS categoria_nombre,
                dm.cantidad,
                dm.tipo_operacion,
                dm.precio_unitario,
                dm.subtotal,
                p.valor_garantia_envase
            FROM Detalle_Movimiento dm
            INNER JOIN Producto p ON dm.id_producto = p.id_producto
            INNER JOIN Categoria c ON p.id_categoria = c.id_categoria
            WHERE dm.id_movimiento = ?
            ORDER BY dm.id_detalle ASC
        """
        self._cursor.execute(sql, (id_movimiento,))
        columns = [col[0] for col in self._cursor.description]
        return [dict(zip(columns, row)) for row in self._cursor.fetchall()]

    def obtener_ultimos_movimientos(
        self,
        limite: int = 10,
        tipo: Optional[str] = None
    ) -> List[Dict[str, Any]]:
        """
        Retorna los últimos movimientos registrados con el resumen de factura y envases.
        Permite filtrar por tipo de movimiento (ej. 'VENTA').
        """
        sql = """
            SELECT TOP (?)
                m.id_movimiento,
                m.fecha_hora,
                m.tipo_movimiento,
                m.estado,
                c.id_cliente,
                c.nombre_comercial AS cliente_nombre,
                f.numero_factura,
                f.total AS total_factura,
                f.metodo_pago,
                ISNULL(SUM(CASE WHEN dm.tipo_operacion = 'ENTREGA' THEN dm.cantidad ELSE 0 END), 0) AS envases_entregados,
                ISNULL(SUM(CASE WHEN dm.tipo_operacion = 'RECOLECCION' THEN dm.cantidad ELSE 0 END), 0) AS envases_recolectados
            FROM Movimiento m
            INNER JOIN Cliente c ON m.id_cliente = c.id_cliente
            LEFT JOIN Factura f ON f.id_movimiento = m.id_movimiento
            LEFT JOIN Detalle_Movimiento dm ON dm.id_movimiento = m.id_movimiento
            WHERE 1=1
        """
        params = [limite]
        if tipo:
            sql += " AND m.tipo_movimiento = ?"
            params.append(tipo)

        sql += """
            GROUP BY 
                m.id_movimiento, m.fecha_hora, m.tipo_movimiento,
                m.estado, c.id_cliente, c.nombre_comercial,
                f.numero_factura, f.total, f.metodo_pago
            ORDER BY m.fecha_hora DESC
        """
        self._cursor.execute(sql, tuple(params))
        columns = [col[0] for col in self._cursor.description]
        results = []
        for row in self._cursor.fetchall():
            d = dict(zip(columns, row))
            d['cliente'] = d.get('cliente_nombre')
            d['total'] = float(d['total_factura']) if d.get('total_factura') is not None else 0.0
            results.append(d)
        return results

    def obtener_todos_los_movimientos(
        self,
        tipo: Optional[str] = None
    ) -> List[Dict[str, Any]]:
        """
        Lista de movimientos históricos con filtros para la vista de Historial de Ventas.
        """
        sql = """
            SELECT 
                m.id_movimiento,
                m.fecha_hora,
                m.tipo_movimiento,
                m.estado,
                c.id_cliente,
                c.nombre_comercial AS cliente_nombre,
                c.ruc_cedula AS cliente_ruc,
                u.nombre_usuario,
                v.placa AS vehiculo_placa,
                f.id_factura,
                f.numero_factura,
                f.total AS total_factura,
                f.metodo_pago,
                ISNULL(SUM(CASE WHEN dm.tipo_operacion = 'ENTREGA' THEN dm.cantidad ELSE 0 END), 0) AS envases_entregados,
                ISNULL(SUM(CASE WHEN dm.tipo_operacion = 'RECOLECCION' THEN dm.cantidad ELSE 0 END), 0) AS envases_recolectados
            FROM Movimiento m
            INNER JOIN Cliente c ON m.id_cliente = c.id_cliente
            INNER JOIN Usuario u ON m.id_usuario = u.id_usuario
            LEFT JOIN Vehiculo v ON m.id_vehiculo = v.id_vehiculo
            LEFT JOIN Factura f ON f.id_movimiento = m.id_movimiento
            LEFT JOIN Detalle_Movimiento dm ON dm.id_movimiento = m.id_movimiento
            WHERE 1=1
        """
        params = []
        if tipo:
            sql += " AND m.tipo_movimiento = ?"
            params.append(tipo)

        sql += """
            GROUP BY 
                m.id_movimiento, m.fecha_hora, m.tipo_movimiento,
                m.estado, c.id_cliente, c.nombre_comercial,
                c.ruc_cedula, u.nombre_usuario, v.placa,
                f.id_factura, f.numero_factura, f.total, f.metodo_pago
            ORDER BY m.fecha_hora DESC
        """
        self._cursor.execute(sql, tuple(params))
        columns = [col[0] for col in self._cursor.description]
        return [dict(zip(columns, row)) for row in self._cursor.fetchall()]

    def obtener_kpis_dashboard(self) -> Dict[str, Any]:
        """
        Calcula las métricas operativas del día e históricas para el Dashboard.
        """
        # 1. Total ventas hoy y transacciones
        self._cursor.execute("""
            SELECT COUNT(1), ISNULL(SUM(f.total), 0)
            FROM Factura f
            INNER JOIN Movimiento m ON f.id_movimiento = m.id_movimiento
            WHERE CAST(m.fecha_hora AS DATE) = CAST(GETDATE() AS DATE)
              AND m.tipo_movimiento = 'VENTA'
              AND f.estado <> 'ANULADA'
        """)
        row_hoy = self._cursor.fetchone()
        transacciones_hoy = int(row_hoy[0]) if row_hoy else 0
        ventas_hoy = float(row_hoy[1]) if row_hoy else 0.0

        # 2. Clientes activos
        self._cursor.execute("SELECT COUNT(1) FROM Cliente WHERE estado = 1")
        clientes_activos = int(self._cursor.fetchone()[0])

        # 3. Productos con stock crítico
        self._cursor.execute("SELECT COUNT(1) FROM Producto WHERE stock_bodega <= 5 AND estado = 1")
        stock_critico = int(self._cursor.fetchone()[0])

        # 4. Total envases en calle (prestados a clientes)
        self._cursor.execute("SELECT ISNULL(SUM(saldo_envases), 0) FROM Cliente WHERE estado = 1")
        envases_en_calle = int(self._cursor.fetchone()[0])

        # 5. Ventas de la semana actual (Lunes a Domingo) para gráfico Chart.js
        today = datetime.now().date()
        lunes = today - timedelta(days=today.weekday())
        domingo = lunes + timedelta(days=6)

        self._cursor.execute("""
            SELECT 
                CAST(m.fecha_hora AS DATE) AS fecha,
                ISNULL(SUM(f.total), 0) AS total_dia
            FROM Movimiento m
            INNER JOIN Factura f ON f.id_movimiento = m.id_movimiento
            WHERE CAST(m.fecha_hora AS DATE) BETWEEN ? AND ?
              AND m.tipo_movimiento = 'VENTA'
              AND f.estado <> 'ANULADA'
            GROUP BY CAST(m.fecha_hora AS DATE)
            ORDER BY fecha ASC
        """, (lunes, domingo))

        ventas_por_fecha = {row[0]: float(row[1]) for row in self._cursor.fetchall()}

        dias_nombres = ['Lun', 'Mar', 'Mié', 'Jue', 'Vie', 'Sáb', 'Dom']
        ventas_semana = []
        for i in range(7):
            fecha_dia = lunes + timedelta(days=i)
            ventas_semana.append({
                'dia': dias_nombres[i],
                'fecha': fecha_dia.strftime('%d/%m'),
                'total': ventas_por_fecha.get(fecha_dia, 0.0)
            })

        return {
            'ventas_hoy': ventas_hoy,
            'transacciones_hoy': transacciones_hoy,
            'clientes_activos': clientes_activos,
            'stock_critico': stock_critico,
            'envases_en_calle': envases_en_calle,
            'ventas_semana': ventas_semana
        }
