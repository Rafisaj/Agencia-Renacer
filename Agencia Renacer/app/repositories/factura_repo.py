# =============================================================================
# app/repositories/factura_repo.py - Repositorio de Facturación Fiscal y Reportes
#
# PRINCIPIO S (SRP): Acceso a datos para Factura, Configuracion_Empresa y consultas
#                    de reportes gerenciales (Ventas, Envases en calle, Inventario).
# PRINCIPIO D (DIP): Inyección del cursor activo desde la capa de servicio.
# =============================================================================

import logging
from typing import Optional, List, Dict, Any, Tuple
import pyodbc

logger = logging.getLogger(__name__)


class FacturaRepository:
    """Repositorio de datos para comprobantes fiscales DGI y reportes analíticos."""

    def __init__(self, cursor: pyodbc.Cursor):
        self._cursor = cursor

    # -------------------------------------------------------------------------
    # CONFIGURACIÓN EMPRESA Y CONCURRENCIA DE CORRELATIVOS
    # -------------------------------------------------------------------------

    def obtener_configuracion_empresa(self) -> Dict[str, Any]:
        """
        Retorna los datos fiscales de la empresa emisora.
        Si la tabla está vacía, inserta el registro base por defecto.
        """
        sql = """
            SELECT TOP 1
                id_config, razon_social, nombre_comercial, ruc,
                direccion_matriz, telefono, email, actividad_economica,
                logo_path, serie_factura, correlativo_actual, fecha_inicio_actividades
            FROM Configuracion_Empresa
        """
        self._cursor.execute(sql)
        row = self._cursor.fetchone()
        if not row:
            # Inicializar registro base
            insert_sql = """
                INSERT INTO Configuracion_Empresa (
                    razon_social, nombre_comercial, ruc, direccion_matriz,
                    telefono, email, actividad_economica, serie_factura,
                    correlativo_actual, fecha_inicio_actividades
                )
                VALUES (
                    'Agencia Renacer, S.A.', 'Agencia Renacer', 'J0310000000001',
                    'Managua, Nicaragua - Reparto Central, Módulo 4',
                    '+505 2222-0000', 'facturacion@agenciarenacer.com',
                    'Distribución de Bebidas y Gestión de Envases Retornables',
                    'B-001', 0, GETDATE()
                )
            """
            self._cursor.execute(insert_sql)
            self._cursor.execute(sql)
            row = self._cursor.fetchone()

        columns = [col[0] for col in self._cursor.description]
        return dict(zip(columns, row))

    def obtener_siguiente_correlativo_y_bloquear(self) -> Tuple[str, int]:
        """
        Bloquea la fila con UPDLOCK / ROWLOCK para garantizar concurrencia atómica,
        incrementa el correlativo y retorna (numero_factura, nuevo_correlativo).
        Ejemplo retornado: ('B-001-000045', 45)
        """
        # Asegurar que existe registro
        self.obtener_configuracion_empresa()

        sql_lock = """
            SELECT serie_factura, correlativo_actual
            FROM Configuracion_Empresa WITH (UPDLOCK, ROWLOCK)
        """
        self._cursor.execute(sql_lock)
        row = self._cursor.fetchone()
        serie = row[0] if row else 'B-001'
        correlativo_actual = row[1] if row else 0

        nuevo_correlativo = correlativo_actual + 1
        numero_factura = f"{serie}-{nuevo_correlativo:05d}"

        # Actualizar correlativo atómicamente
        sql_update = "UPDATE Configuracion_Empresa SET correlativo_actual = ?"
        self._cursor.execute(sql_update, (nuevo_correlativo,))
        logger.info(f"Correlativo fiscal asignado: {numero_factura} (#{nuevo_correlativo}).")

        return numero_factura, nuevo_correlativo

    def actualizar_correlativo_factura(self, nuevo_correlativo: int) -> None:
        """Actualiza manualmente el correlativo si es requerido."""
        self._cursor.execute(
            "UPDATE Configuracion_Empresa SET correlativo_actual = ?",
            (nuevo_correlativo,)
        )

    # -------------------------------------------------------------------------
    # OPERACIONES CRUD DE FACTURA
    # -------------------------------------------------------------------------

    def crear_factura(self, datos: Dict[str, Any]) -> int:
        """Inserta el comprobante fiscal en la tabla Factura."""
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
                datos['id_movimiento'],
                datos['numero_factura'],
                float(datos.get('subtotal', 0.0)),
                float(datos.get('iva_porcentaje', 15.0)),
                float(datos.get('iva_monto', 0.0)),
                float(datos.get('total', 0.0)),
                datos.get('metodo_pago', 'Efectivo'),
                datos.get('estado', 'EMITIDA'),
                datos.get('observaciones')
            )
        )
        factura_id = self._cursor.fetchone()[0]
        logger.info(f"Factura #{datos['numero_factura']} registrada con ID #{factura_id}.")
        return factura_id

    def obtener_factura_por_id(self, id_factura: int) -> Optional[Dict[str, Any]]:
        """
        Obtiene la factura con todos los JOINs a Movimiento, Cliente, Usuario y Vehículo.
        """
        sql = """
            SELECT 
                f.id_factura,
                f.id_movimiento,
                f.numero_factura,
                f.fecha_emision,
                f.subtotal,
                f.iva_porcentaje,
                f.iva_monto,
                f.total,
                f.metodo_pago,
                f.estado,
                f.observaciones,
                m.fecha_hora AS movimiento_fecha,
                m.tipo_movimiento,
                m.observacion AS movimiento_observacion,
                c.id_cliente,
                c.nombre_comercial AS cliente_nombre,
                c.nombre_contacto AS cliente_contacto,
                c.ruc_cedula AS cliente_ruc,
                c.telefono AS cliente_telefono,
                c.direccion AS cliente_direccion,
                c.saldo_envases AS cliente_saldo_envases,
                u.nombre_completo AS usuario_nombre,
                u.nombre_usuario,
                v.placa AS vehiculo_placa,
                v.marca AS vehiculo_marca,
                v.modelo AS vehiculo_modelo
            FROM Factura f
            INNER JOIN Movimiento m ON f.id_movimiento = m.id_movimiento
            INNER JOIN Cliente c ON m.id_cliente = c.id_cliente
            INNER JOIN Usuario u ON m.id_usuario = u.id_usuario
            LEFT JOIN Vehiculo v ON m.id_vehiculo = v.id_vehiculo
            WHERE f.id_factura = ?
        """
        self._cursor.execute(sql, (id_factura,))
        row = self._cursor.fetchone()
        if not row:
            return None
        columns = [col[0] for col in self._cursor.description]
        return dict(zip(columns, row))

    def obtener_factura_por_movimiento(self, id_movimiento: int) -> Optional[Dict[str, Any]]:
        """Busca si un movimiento ya cuenta con una factura emitida."""
        sql = "SELECT id_factura, numero_factura, total, estado FROM Factura WHERE id_movimiento = ?"
        self._cursor.execute(sql, (id_movimiento,))
        row = self._cursor.fetchone()
        if not row:
            return None
        columns = [col[0] for col in self._cursor.description]
        return dict(zip(columns, row))

    def actualizar_estado_factura(
        self,
        id_factura: int,
        estado: str,
        motivo: Optional[str] = None
    ) -> bool:
        """Actualiza el estado de la factura (Ej: 'ANULADA')."""
        if motivo:
            sql = """
                UPDATE Factura
                SET estado = ?,
                    observaciones = ISNULL(observaciones, '') + ' [ANULADA: ' + ? + ']'
                WHERE id_factura = ?
            """
            self._cursor.execute(sql, (estado.upper(), motivo.strip(), id_factura))
        else:
            sql = "UPDATE Factura SET estado = ? WHERE id_factura = ?"
            self._cursor.execute(sql, (estado.upper(), id_factura))

        return self._cursor.rowcount > 0

    def obtener_historial_facturas(
        self,
        fecha_inicio: Optional[str] = None,
        fecha_fin: Optional[str] = None,
        estado: Optional[str] = None
    ) -> List[Dict[str, Any]]:
        """
        Retorna la lista de comprobantes fiscales con soporte de filtros.
        """
        sql = """
            SELECT 
                f.id_factura,
                f.id_movimiento,
                f.numero_factura,
                f.fecha_emision,
                f.subtotal,
                f.iva_monto,
                f.total,
                f.metodo_pago,
                f.estado,
                c.nombre_comercial AS cliente_nombre,
                c.ruc_cedula AS cliente_ruc,
                u.nombre_usuario
            FROM Factura f
            INNER JOIN Movimiento m ON f.id_movimiento = m.id_movimiento
            INNER JOIN Cliente c ON m.id_cliente = c.id_cliente
            INNER JOIN Usuario u ON m.id_usuario = u.id_usuario
            WHERE 1=1
        """
        params = []

        if fecha_inicio:
            sql += " AND CAST(f.fecha_emision AS DATE) >= ?"
            params.append(fecha_inicio)

        if fecha_fin:
            sql += " AND CAST(f.fecha_emision AS DATE) <= ?"
            params.append(fecha_fin)

        if estado:
            sql += " AND f.estado = ?"
            params.append(estado.upper())

        sql += " ORDER BY f.fecha_emision DESC"

        self._cursor.execute(sql, tuple(params))
        columns = [col[0] for col in self._cursor.description]
        return [dict(zip(columns, row)) for row in self._cursor.fetchall()]

    def obtener_detalles_factura(self, id_movimiento: int) -> List[Dict[str, Any]]:
        """Obtiene las líneas de producto detalladas de la factura."""
        sql = """
            SELECT 
                dm.id_detalle,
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

    # -------------------------------------------------------------------------
    # CONSULTAS DE REPORTES GERENCIALES
    # -------------------------------------------------------------------------

    def obtener_reporte_ventas_dia(
        self,
        fecha_inicio: Optional[str] = None,
        fecha_fin: Optional[str] = None
    ) -> List[Dict[str, Any]]:
        """Reporte detallado de ventas por rango de fechas."""
        sql = """
            SELECT 
                CAST(f.fecha_emision AS DATE) AS fecha,
                f.numero_factura,
                c.nombre_comercial AS cliente,
                c.ruc_cedula,
                f.metodo_pago,
                f.subtotal,
                f.iva_monto,
                f.total,
                f.estado,
                u.nombre_usuario AS vendedor
            FROM Factura f
            INNER JOIN Movimiento m ON f.id_movimiento = m.id_movimiento
            INNER JOIN Cliente c ON m.id_cliente = c.id_cliente
            INNER JOIN Usuario u ON m.id_usuario = u.id_usuario
            WHERE 1=1
        """
        params = []
        if fecha_inicio:
            sql += " AND CAST(f.fecha_emision AS DATE) >= ?"
            params.append(fecha_inicio)
        else:
            sql += " AND CAST(f.fecha_emision AS DATE) >= CAST(DATEADD(day, -30, GETDATE()) AS DATE)"

        if fecha_fin:
            sql += " AND CAST(f.fecha_emision AS DATE) <= ?"
            params.append(fecha_fin)

        sql += " ORDER BY f.fecha_emision DESC"

        self._cursor.execute(sql, tuple(params))
        columns = [col[0] for col in self._cursor.description]
        return [dict(zip(columns, row)) for row in self._cursor.fetchall()]

    def obtener_reporte_envases_calle(self) -> List[Dict[str, Any]]:
        """
        Reporte de control de envases en posesión de clientes con alertas
        para los que exceden el límite de crédito de envases.
        """
        sql = """
            SELECT 
                c.id_cliente,
                c.nombre_comercial,
                c.nombre_contacto,
                c.ruc_cedula,
                c.telefono,
                c.saldo_envases,
                c.limite_credito_envases,
                c.saldo_dinero,
                c.limite_credito_dinero,
                CASE 
                    WHEN c.limite_credito_envases > 0 AND c.saldo_envases > c.limite_credito_envases THEN 1 
                    ELSE 0 
                END AS limite_excedido,
                (
                    SELECT MAX(m.fecha_hora) 
                    FROM Movimiento m 
                    WHERE m.id_cliente = c.id_cliente
                ) AS ultima_visita
            FROM Cliente c
            WHERE c.saldo_envases > 0 OR c.estado = 1
            ORDER BY c.saldo_envases DESC, c.nombre_comercial ASC
        """
        self._cursor.execute(sql)
        columns = [col[0] for col in self._cursor.description]
        return [dict(zip(columns, row)) for row in self._cursor.fetchall()]

    def obtener_reporte_inventario(self) -> List[Dict[str, Any]]:
        """
        Reporte de existencias y valorización total del inventario en bodega:
        - Costo Total = stock_bodega * precio_costo
        - Venta Total = stock_bodega * precio_venta
        """
        sql = """
            SELECT 
                p.id_producto,
                p.codigo,
                p.nombre,
                c.nombre AS categoria,
                p.stock_bodega,
                p.precio_costo,
                p.precio_venta,
                p.valor_garantia_envase,
                (p.stock_bodega * p.precio_costo) AS valor_costo_total,
                (p.stock_bodega * p.precio_venta) AS valor_venta_total,
                p.estado
            FROM Producto p
            INNER JOIN Categoria c ON p.id_categoria = c.id_categoria
            WHERE p.estado = 1
            ORDER BY c.nombre ASC, p.nombre ASC
        """
        self._cursor.execute(sql)
        columns = [col[0] for col in self._cursor.description]
        return [dict(zip(columns, row)) for row in self._cursor.fetchall()]
