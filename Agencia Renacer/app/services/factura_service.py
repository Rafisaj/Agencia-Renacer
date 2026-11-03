# =============================================================================
# app/services/factura_service.py - Servicio Fiscal de Facturación y Reportes
#
# PRINCIPIO S (SRP): Lógica fiscal según normativa DGI Nicaragua, cálculo estricto
#                    de IVA 15%, manejo concurrente de correlativos y reportes.
# PRINCIPIO D (DIP): Inyección del cursor y orquestación de FacturaRepository.
# =============================================================================

import logging
from typing import Optional, List, Dict, Any, Tuple
import pyodbc

from app.repositories.factura_repo import FacturaRepository
from app.repositories.movimiento_repo import MovimientoRepository
from app.models.factura import Factura, ConfiguracionEmpresa

logger = logging.getLogger(__name__)


class FacturaService:
    """Servicio con las reglas de negocio y cálculo fiscal para facturación DGI."""

    IVA_PORCENTAJE = 15.00  # Tasa de IVA estándar en Nicaragua

    def __init__(self, cursor: pyodbc.Cursor):
        self._cursor = cursor
        self._repo = FacturaRepository(cursor)
        self._mov_repo = MovimientoRepository(cursor)

    # -------------------------------------------------------------------------
    # GENERACIÓN Y ANULACIÓN FISCAL
    # -------------------------------------------------------------------------

    def generar_factura(
        self,
        id_movimiento: int,
        metodo_pago: str = 'Efectivo',
        observaciones: Optional[str] = None
    ) -> int:
        """
        Genera la factura fiscal vinculada a un movimiento de Venta.

        ALGORITMO FISCAL DGI:
        1. Validar que el movimiento exista, sea de tipo 'VENTA' y no tenga factura previa.
        2. CÁLCULO DE TOTALES:
           - Solo las gaseosas o productos de venta suman al subtotal.
           - Los envases en préstamo (tipo_operacion='ENTREGA' de categoría envase) NO generan IVA ni costo monetario.
           - IVA = subtotal * 15%.
           - Total = subtotal + IVA.
        3. GENERACIÓN DE CORRELATIVO SEGURO (UPDLOCK):
           - Asigna el siguiente correlativo secuencial (Ej: B-001-000045) de forma atómica.
        4. Inserción en tabla Factura.
        """
        # 1. Validar movimiento
        movimiento = self._mov_repo.obtener_movimiento_por_id(id_movimiento)
        if not movimiento:
            raise ValueError(f"No se encontró el movimiento transaccional #{id_movimiento}.")

        if movimiento.get('tipo_movimiento') != 'VENTA':
            raise ValueError(
                f"No se puede emitir factura para un movimiento de tipo '{movimiento.get('tipo_movimiento')}'. "
                f"Solo los movimientos de tipo 'VENTA' son facturables."
            )

        factura_existente = self._repo.obtener_factura_por_movimiento(id_movimiento)
        if factura_existente:
            raise ValueError(
                f"El movimiento #{id_movimiento} ya tiene la factura #{factura_existente['numero_factura']} emitida."
            )

        # 2. Consultar líneas de detalle y calcular importes gravables
        detalles = self._repo.obtener_detalles_factura(id_movimiento)
        if not detalles:
            raise ValueError(f"El movimiento #{id_movimiento} no tiene líneas de detalle registradas.")

        subtotal_gravable = 0.0
        for d in detalles:
            cat_nombre = str(d.get('categoria_nombre', '')).lower()
            tipo_op = str(d.get('tipo_operacion', '')).upper()

            # REGLA FISCAL: Los envases en entrega de préstamo no suman dinero ni IVA
            if 'envase' in cat_nombre or tipo_op == 'RECOLECCION':
                continue

            precio = float(d.get('precio_unitario', 0.0))
            cant = int(d.get('cantidad', 0))
            subtotal_gravable += (cant * precio)

        iva_monto = round(subtotal_gravable * (self.IVA_PORCENTAJE / 100.0), 2)
        total_factura = round(subtotal_gravable + iva_monto, 2)

        # 3. Asignación concurrente del correlativo DGI
        numero_factura, _ = self._repo.obtener_siguiente_correlativo_y_bloquear()

        # 4. Inserción del comprobante fiscal
        datos_factura = {
            'id_movimiento': id_movimiento,
            'numero_factura': numero_factura,
            'subtotal': subtotal_gravable,
            'iva_porcentaje': self.IVA_PORCENTAJE,
            'iva_monto': iva_monto,
            'total': total_factura,
            'metodo_pago': metodo_pago,
            'estado': 'EMITIDA',
            'observaciones': observaciones or movimiento.get('observacion')
        }

        factura_id = self._repo.crear_factura(datos_factura)
        return factura_id

    def anular_factura(
        self,
        id_factura: int,
        motivo: str,
        id_usuario: int
    ) -> bool:
        """
        Anula un comprobante fiscal y REVIERTE todos sus efectos
        (todo dentro de la misma transacción):
        1. Valida que la factura exista y no esté anulada.
        2. Por cada línea del movimiento:
           - ENTREGA:     el producto vuelve a bodega (Kardex ENTRADA) y,
                          si es retornable, baja el saldo de envases del cliente.
           - RECOLECCION: los envases salen de bodega (Kardex SALIDA) y
                          vuelven al saldo del cliente.
        3. Si la venta fue al crédito, descuenta el total de la deuda del cliente.
        4. Marca la factura como 'ANULADA' y el movimiento como 'ANULADO'.
        """
        # Import local para evitar dependencia circular entre servicios
        from app.services.venta_service import VentaService

        if not motivo or len(motivo.strip()) < 5:
            raise ValueError("Debe ingresar un motivo detallado de anulación (mínimo 5 caracteres).")

        factura = self._repo.obtener_factura_por_id(id_factura)
        if not factura:
            raise ValueError(f"Factura fiscal #{id_factura} no encontrada.")

        if factura.get('estado') == 'ANULADA':
            raise ValueError(f"La factura #{factura['numero_factura']} ya se encuentra anulada.")

        id_movimiento = factura['id_movimiento']
        movimiento = self._mov_repo.obtener_movimiento_por_id(id_movimiento)
        if not movimiento:
            raise ValueError(f"No se encontró el movimiento #{id_movimiento} de la factura.")
        id_cliente = movimiento['id_cliente']
        referencia = f"Anulación factura {factura['numero_factura']}"

        # 2. Revertir inventario, Kardex y envases
        for d in self._mov_repo.obtener_detalles_movimiento(id_movimiento):
            cantidad = int(d['cantidad'])
            fue_entrega = str(d['tipo_operacion']).upper() == 'ENTREGA'
            operacion_inversa = 'RECOLECCION' if fue_entrega else 'ENTREGA'
            try:
                stock_resultante = self._mov_repo.actualizar_stock_producto(
                    id_producto=d['id_producto'],
                    cantidad=cantidad,
                    tipo_operacion=operacion_inversa
                )
            except ValueError:
                raise ValueError(
                    f"No se puede anular: ya no hay stock suficiente de '{d['producto_nombre']}' "
                    f"para devolver los {cantidad} envases recolectados."
                )
            self._mov_repo.crear_kardex(
                id_producto=d['id_producto'],
                tipo_movimiento='ENTRADA' if fue_entrega else 'SALIDA',
                cantidad=cantidad,
                stock_resultante=stock_resultante,
                id_movimiento_referencia=id_movimiento,
                id_usuario=id_usuario,
                motivo=referencia
            )
            if VentaService._es_retornable(d):
                self._mov_repo.actualizar_saldo_envases_cliente(
                    id_cliente=id_cliente,
                    cantidad=cantidad,
                    tipo_operacion=operacion_inversa
                )

        # 3. Revertir la deuda si fue al crédito
        if str(factura.get('metodo_pago', '')).strip().lower() in ('crédito', 'credito'):
            self._mov_repo.actualizar_saldo_dinero_cliente(id_cliente, -float(factura['total']))

        # 4. Estados
        self._mov_repo.actualizar_estado_movimiento(id_movimiento, 'ANULADO')
        resultado = self._repo.actualizar_estado_factura(
            id_factura=id_factura,
            estado='ANULADA',
            motivo=motivo.strip()
        )
        logger.info(f"Factura {factura['numero_factura']} anulada por usuario #{id_usuario}; efectos revertidos.")
        return resultado

    # -------------------------------------------------------------------------
    # CONSULTAS
    # -------------------------------------------------------------------------

    def obtener_factura_completa(self, id_factura: int) -> Dict[str, Any]:
        """
        Retorna la factura completa, datos de la empresa emisora y líneas de detalle.
        """
        factura = self._repo.obtener_factura_por_id(id_factura)
        if not factura:
            raise ValueError(f"No se encontró la factura fiscal con ID #{id_factura}.")

        empresa = self._repo.obtener_configuracion_empresa()
        detalles = self._repo.obtener_detalles_factura(factura['id_movimiento'])

        return {
            'factura': factura,
            'empresa': empresa,
            'detalles': detalles
        }

    def listar_facturas(
        self,
        fecha_inicio: Optional[str] = None,
        fecha_fin: Optional[str] = None,
        estado: Optional[str] = None
    ) -> List[Dict[str, Any]]:
        """Retorna la lista de facturas emitidas con formato para visualización."""
        return self._repo.obtener_historial_facturas(
            fecha_inicio=fecha_inicio,
            fecha_fin=fecha_fin,
            estado=estado
        )

    # -------------------------------------------------------------------------
    # REPORTES GERENCIALES Y FISCALES
    # -------------------------------------------------------------------------

    def generar_reporte_ventas_dia(
        self,
        fecha_inicio: Optional[str] = None,
        fecha_fin: Optional[str] = None
    ) -> Dict[str, Any]:
        """Genera el consolidado de ventas y facturación en el período."""
        filas = self._repo.obtener_reporte_ventas_dia(fecha_inicio, fecha_fin)

        total_subtotal = sum(float(r.get('subtotal', 0.0)) for r in filas if r.get('estado') == 'EMITIDA')
        total_iva = sum(float(r.get('iva_monto', 0.0)) for r in filas if r.get('estado') == 'EMITIDA')
        total_facturado = sum(float(r.get('total', 0.0)) for r in filas if r.get('estado') == 'EMITIDA')
        total_anuladas = sum(1 for r in filas if r.get('estado') == 'ANULADA')

        return {
            'filas': filas,
            'total_transacciones': len(filas),
            'total_subtotal': total_subtotal,
            'total_iva': total_iva,
            'total_facturado': total_facturado,
            'total_anuladas': total_anuladas
        }

    def generar_reporte_envases_calle(self) -> Dict[str, Any]:
        """Genera el reporte de saldo de envases prestados en la calle por cliente."""
        filas = self._repo.obtener_reporte_envases_calle()

        total_envases_calle = sum(int(r.get('saldo_envases', 0)) for r in filas)
        total_clientes_con_deuda = sum(1 for r in filas if int(r.get('saldo_envases', 0)) > 0)
        total_clientes_excedidos = sum(1 for r in filas if r.get('limite_excedido') == 1)

        return {
            'filas': filas,
            'total_envases_calle': total_envases_calle,
            'total_clientes_con_deuda': total_clientes_con_deuda,
            'total_clientes_excedidos': total_clientes_excedidos
        }

    def generar_reporte_inventario(self) -> Dict[str, Any]:
        """Genera el inventario valorizado de bodega (costo vs venta)."""
        filas = self._repo.obtener_reporte_inventario()

        total_unidades = sum(int(r.get('stock_bodega', 0)) for r in filas)
        valor_costo_total = sum(float(r.get('valor_costo_total', 0.0)) for r in filas)
        valor_venta_total = sum(float(r.get('valor_venta_total', 0.0)) for r in filas)
        ganancia_potencial = valor_venta_total - valor_costo_total

        return {
            'filas': filas,
            'total_unidades': total_unidades,
            'valor_costo_total': valor_costo_total,
            'valor_venta_total': valor_venta_total,
            'ganancia_potencial': ganancia_potencial
        }
