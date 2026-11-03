# =============================================================================
# app/services/venta_service.py - Servicio Transaccional de Ventas y Envases
#
# PRINCIPIO S (SRP): Orquesta la lógica algorítmica y las reglas transaccionales
#                    de venta, préstamo/recolección de envases y facturación.
# PRINCIPIO D (DIP): Recibe el cursor pyodbc y orquesta los repositorios.
#
# REGLAS IMPORTANTES:
#   - El PRECIO siempre se toma del catálogo (tabla Producto), nunca del navegador.
#   - El dinero se calcula con Decimal (2 decimales) para evitar errores de redondeo.
#   - TODAS las validaciones (stock, límites de envases y de crédito) se hacen
#     ANTES de escribir en la base de datos.
# =============================================================================

import logging
from collections import defaultdict
from dataclasses import dataclass
from decimal import Decimal, ROUND_HALF_UP
from typing import Optional, List, Dict, Any
import pyodbc

from app.repositories.movimiento_repo import MovimientoRepository
from app.repositories.cliente_repo import ClienteRepository
from app.repositories.inventario_repo import InventarioRepository
from app.repositories.factura_repo import FacturaRepository

logger = logging.getLogger(__name__)

CENTAVO = Decimal('0.01')
TIPOS_OPERACION = ('ENTREGA', 'RECOLECCION')
METODOS_PAGO = {
    'efectivo': 'Efectivo',
    'credito': 'Crédito',
    'crédito': 'Crédito',
    'transferencia': 'Transferencia',
}


def a_dinero(valor) -> Decimal:
    """Convierte cualquier número a Decimal con 2 decimales (redondeo comercial)."""
    return Decimal(str(valor or 0)).quantize(CENTAVO, rounding=ROUND_HALF_UP)


@dataclass
class LineaVenta:
    """
    DTO para cada fila del pedido o recolección.
    `precio_unitario` se conserva por compatibilidad con los formularios,
    pero el servicio lo IGNORA: el precio real sale del catálogo.
    """
    id_producto: int
    cantidad: int
    tipo_operacion: str = 'ENTREGA'  # 'ENTREGA' o 'RECOLECCION'
    precio_unitario: float = 0.0


@dataclass
class ResultadoVenta:
    """DTO con el resultado de la transacción exitosa."""
    id_movimiento: int
    factura_id: Optional[int]
    numero_factura: Optional[str]
    subtotal: float
    iva: float
    total: float
    envases_entregados: int
    envases_recolectados: int


class VentaService:
    """
    Servicio Central de Ventas y Control de Envases Retornables.
    Asegura la atomicidad y las reglas de negocio estrictas.
    """

    IVA_PORCENTAJE = Decimal('15.00')  # Ley Fiscal de Nicaragua (DGI)

    def __init__(self, cursor: pyodbc.Cursor):
        self._cursor = cursor
        self._mov_repo = MovimientoRepository(cursor)
        self._cli_repo = ClienteRepository(cursor)
        self._inv_repo = InventarioRepository(cursor)

    # -------------------------------------------------------------------------
    # REGLAS DE CLASIFICACIÓN DE PRODUCTOS
    # -------------------------------------------------------------------------

    @staticmethod
    def _es_envase_puro(prod: Dict[str, Any]) -> bool:
        return 'envase' in str(prod.get('categoria_nombre', '')).lower()

    @staticmethod
    def _es_retornable(prod: Dict[str, Any]) -> bool:
        categoria = str(prod.get('categoria_nombre', '')).lower()
        return (
            float(prod.get('valor_garantia_envase', 0) or 0) > 0
            or 'envase' in categoria
            or 'retornable' in categoria
        )

    def _precio_linea(self, prod: Dict[str, Any], tipo_operacion: str) -> Decimal:
        """
        Precio unitario oficial de la línea (desde el catálogo):
        - Recolección: no se cobra.
        - Envase vacío entregado: es un préstamo, no se cobra.
        - Resto: precio_venta del producto.
        """
        if tipo_operacion == 'RECOLECCION' or self._es_envase_puro(prod):
            return Decimal('0.00')
        return a_dinero(prod.get('precio_venta', 0))

    # -------------------------------------------------------------------------
    # PROCESAMIENTO TRANSACCIONAL DE VENTAS (ALGORITMO PRINCIPAL)
    # -------------------------------------------------------------------------

    def procesar_venta(
        self,
        id_cliente: int,
        id_usuario: int,
        id_vehiculo: Optional[int],
        lineas: List[LineaVenta],
        metodo_pago: str = 'Efectivo',
        observacion: Optional[str] = None,
        numero_factura: Optional[str] = None
    ) -> ResultadoVenta:
        """
        Algoritmo transaccional de venta y recolección de envases:

        FASE 1 - VALIDAR (sin tocar la BD):
           - Cliente existe y está activo; método de pago válido.
           - Cada línea: cantidad > 0, tipo válido, producto existe y está activo.
           - Stock suficiente (sumando todas las líneas del mismo producto).
           - Límite de envases y límite de crédito del cliente.
           - Cálculo de subtotal, IVA 15% y total con precios del catálogo.
        FASE 2 - ESCRIBIR (todo dentro de la misma transacción):
           - Cabecera Movimiento (VENTA o RECOLECCION).
           - Por línea: Detalle_Movimiento, stock, Kardex y saldo de envases.
           - Saldo deudor si es a crédito.
           - Factura con correlativo bloqueado (solo si hay algo que facturar).
        """
        if not lineas:
            raise ValueError("La venta debe contener al menos un producto o envase.")

        # ===================== FASE 1: VALIDACIONES =====================
        cliente = self._cli_repo.obtener_cliente_por_id(id_cliente)
        if not cliente:
            raise ValueError(f"El cliente con ID #{id_cliente} no existe.")
        if not cliente.get('estado', True):
            raise ValueError(f"El cliente '{cliente['nombre_comercial']}' está inactivo.")

        metodo = METODOS_PAGO.get(str(metodo_pago or 'Efectivo').strip().lower())
        if not metodo:
            raise ValueError(f"Método de pago no válido: '{metodo_pago}'.")

        productos: Dict[int, Dict[str, Any]] = {}
        entregas_por_producto: Dict[int, int] = defaultdict(int)
        lineas_validas = []
        envases_a_entregar = 0
        envases_a_recolectar = 0
        subtotal_venta = Decimal('0.00')

        for linea in lineas:
            if linea.cantidad is None or int(linea.cantidad) <= 0:
                raise ValueError(
                    f"La cantidad para cada producto debe ser mayor a 0 (recibido: {linea.cantidad})."
                )
            tipo_op = str(linea.tipo_operacion or 'ENTREGA').upper()
            if tipo_op not in TIPOS_OPERACION:
                raise ValueError(f"Tipo de operación no válido: '{linea.tipo_operacion}'.")

            if linea.id_producto not in productos:
                prod = self._inv_repo.obtener_producto_por_id(linea.id_producto)
                if not prod:
                    raise ValueError(f"El producto con ID #{linea.id_producto} no existe.")
                if not prod.get('estado', True):
                    raise ValueError(f"El producto '{prod['nombre']}' está inactivo.")
                productos[linea.id_producto] = prod
            prod = productos[linea.id_producto]

            precio = self._precio_linea(prod, tipo_op)
            subtotal_linea = (precio * int(linea.cantidad)).quantize(CENTAVO)
            subtotal_venta += subtotal_linea

            if tipo_op == 'ENTREGA':
                entregas_por_producto[linea.id_producto] += int(linea.cantidad)
                if self._es_retornable(prod):
                    envases_a_entregar += int(linea.cantidad)
            elif self._es_retornable(prod):
                envases_a_recolectar += int(linea.cantidad)

            lineas_validas.append((linea, tipo_op, prod, precio, subtotal_linea))

        # Stock: se valida el TOTAL pedido de cada producto (aunque venga en varias líneas)
        for id_prod, total_pedido in entregas_por_producto.items():
            prod = productos[id_prod]
            stock_actual = int(prod.get('stock_bodega', 0) or 0)
            if stock_actual < total_pedido:
                raise ValueError(
                    f"Stock insuficiente para '{prod['nombre']}'. "
                    f"Disponible: {stock_actual}, Solicitado: {total_pedido}."
                )

        # Límite de envases prestados
        saldo_actual_envases = int(cliente.get('saldo_envases', 0) or 0)
        limite_envases = int(cliente.get('limite_credito_envases', 0) or 0)
        nuevo_saldo_envases = saldo_actual_envases + envases_a_entregar - envases_a_recolectar
        if limite_envases > 0 and nuevo_saldo_envases > limite_envases:
            raise ValueError(
                f"Límite de crédito de envases excedido para '{cliente['nombre_comercial']}'. "
                f"Límite autorizado: {limite_envases} unidades. "
                f"Saldo resultante sería: {nuevo_saldo_envases} unidades."
            )

        # Totales fiscales
        iva_monto = (subtotal_venta * self.IVA_PORCENTAJE / Decimal('100')).quantize(
            CENTAVO, rounding=ROUND_HALF_UP)
        total_venta = (subtotal_venta + iva_monto).quantize(CENTAVO)

        # Límite de crédito en dinero (solo ventas al crédito)
        es_credito = metodo == 'Crédito'
        if es_credito:
            limite_dinero = a_dinero(cliente.get('limite_credito_dinero', 0))
            saldo_dinero_actual = a_dinero(cliente.get('saldo_dinero', 0))
            if limite_dinero > 0 and (saldo_dinero_actual + total_venta) > limite_dinero:
                raise ValueError(
                    f"Límite de crédito monetario excedido para '{cliente['nombre_comercial']}'. "
                    f"Límite: C$ {limite_dinero:,.2f}, Deuda Resultante sería: "
                    f"C$ {(saldo_dinero_actual + total_venta):,.2f}."
                )

        # ===================== FASE 2: ESCRITURAS =====================
        tipo_movimiento = 'VENTA' if entregas_por_producto else 'RECOLECCION'
        id_movimiento = self._mov_repo.crear_movimiento(
            id_cliente=id_cliente,
            id_usuario=id_usuario,
            id_vehiculo=id_vehiculo,
            tipo_movimiento=tipo_movimiento,
            estado='COMPLETADO',
            observacion=observacion
        )

        for linea, tipo_op, prod, precio, subtotal_linea in lineas_validas:
            cantidad = int(linea.cantidad)

            # A. Detalle del movimiento (con el precio OFICIAL)
            self._mov_repo.crear_detalle_movimiento(
                id_movimiento=id_movimiento,
                id_producto=linea.id_producto,
                tipo_operacion=tipo_op,
                cantidad=cantidad,
                precio_unitario=precio,
                subtotal=subtotal_linea
            )

            # B. Inventario + Kardex + saldo de envases del cliente
            stock_resultante = self._mov_repo.actualizar_stock_producto(
                id_producto=linea.id_producto,
                cantidad=cantidad,
                tipo_operacion=tipo_op
            )
            es_entrega = tipo_op == 'ENTREGA'
            self._mov_repo.crear_kardex(
                id_producto=linea.id_producto,
                tipo_movimiento='SALIDA' if es_entrega else 'ENTRADA',
                cantidad=cantidad,
                stock_resultante=stock_resultante,
                id_movimiento_referencia=id_movimiento,
                id_usuario=id_usuario,
                motivo=(f"Venta y Despacho Movimiento #{id_movimiento}" if es_entrega
                        else f"Recolección de Envases Movimiento #{id_movimiento}")
            )
            if self._es_retornable(prod):
                self._mov_repo.actualizar_saldo_envases_cliente(
                    id_cliente=id_cliente,
                    cantidad=cantidad,
                    tipo_operacion=tipo_op
                )

        # C. Deuda del cliente si es al crédito
        if es_credito and total_venta > 0:
            self._mov_repo.actualizar_saldo_dinero_cliente(id_cliente, total_venta)

        # D. Factura fiscal (solo si el movimiento es una VENTA)
        factura_id = None
        num_factura = None
        if tipo_movimiento == 'VENTA':
            if numero_factura:
                num_factura = numero_factura
            else:
                fac_repo = FacturaRepository(self._cursor)
                num_factura, _ = fac_repo.obtener_siguiente_correlativo_y_bloquear()

            factura_id = self._mov_repo.crear_factura(
                id_movimiento=id_movimiento,
                numero_factura=num_factura,
                subtotal=subtotal_venta,
                iva_porcentaje=self.IVA_PORCENTAJE,
                iva_monto=iva_monto,
                total=total_venta,
                metodo_pago=metodo,
                estado='EMITIDA',
                observaciones=observacion
            )

        logger.info(
            f"Transacción exitosa: Movimiento #{id_movimiento} ({tipo_movimiento}), "
            f"Factura #{num_factura or '-'}, Total C$ {total_venta:,.2f}, "
            f"Envases (+{envases_a_entregar} / -{envases_a_recolectar})."
        )

        return ResultadoVenta(
            id_movimiento=id_movimiento,
            factura_id=factura_id,
            numero_factura=num_factura,
            subtotal=float(subtotal_venta),
            iva=float(iva_monto),
            total=float(total_venta),
            envases_entregados=envases_a_entregar,
            envases_recolectados=envases_a_recolectar
        )

    # -------------------------------------------------------------------------
    # CONSULTAS Y REPORTES
    # -------------------------------------------------------------------------

    def obtener_detalle_venta(self, id_movimiento: int) -> Dict[str, Any]:
        """Obtiene la ficha integral de un movimiento, cliente y sus detalles."""
        movimiento = self._mov_repo.obtener_movimiento_por_id(id_movimiento)
        if not movimiento:
            raise ValueError(f"No se encontró el movimiento transaccional #{id_movimiento}.")

        detalles = self._mov_repo.obtener_detalles_movimiento(id_movimiento)
        return {
            'movimiento': movimiento,
            'detalles': detalles
        }

    def listar_historial_ventas(self, tipo: Optional[str] = None) -> List[Dict[str, Any]]:
        """Retorna el listado histórico de transacciones."""
        return self._mov_repo.obtener_todos_los_movimientos(tipo=tipo)

    def obtener_vehiculos_disponibles(self) -> List[Dict[str, Any]]:
        """Retorna la flota de vehículos activos para asociar a la entrega."""
        return self._mov_repo.obtener_vehiculos_activos()

    def obtener_resumen_dashboard(self) -> Dict[str, Any]:
        """Retorna los KPIs reales consolidados para el dashboard."""
        return self._mov_repo.obtener_kpis_dashboard()
