# =============================================================================
# tests/test_reglas_negocio.py - Pruebas de las correcciones de la revisión
#
# Cubre: precio desde el catálogo, validaciones antes de escribir, recolecciones,
# anulación con reversión, abonos y monto cobrado del chofer.
# No requiere SQL Server: todos los repositorios están simulados (MagicMock).
# =============================================================================

import pytest
from decimal import Decimal
from unittest.mock import MagicMock, patch, call

from tests.test_venta_service import (
    make_cliente, make_gaseosa, make_envase, setup_escritura, run_venta,
)


@pytest.fixture
def venta_service():
    from app.services.venta_service import VentaService
    svc = VentaService(MagicMock())
    svc._mov_repo = MagicMock()
    svc._cli_repo = MagicMock()
    svc._inv_repo = MagicMock()
    return svc


# -----------------------------------------------------------------------------
# PRECIO SIEMPRE DESDE EL CATÁLOGO
# -----------------------------------------------------------------------------

class TestPrecioCatalogo:

    @pytest.mark.parametrize("precio_enviado", [1.0, -25.0, 0.0, 9999.0])
    def test_precio_del_navegador_se_ignora(self, venta_service, precio_enviado):
        """Sin importar el precio que mande el formulario, se cobra C$35 (catálogo)."""
        from app.services.venta_service import LineaVenta
        r = run_venta(
            venta_service,
            lineas=[LineaVenta(1, 2, 'ENTREGA', precio_enviado)],
            productos_map={1: make_gaseosa(precio_venta=35.0)},
        )
        assert r.subtotal == pytest.approx(70.0)
        assert r.total == pytest.approx(80.50)
        kwargs = venta_service._mov_repo.crear_detalle_movimiento.call_args[1]
        assert kwargs['precio_unitario'] == Decimal('35.00')

    def test_montos_son_decimal(self, venta_service):
        """El dinero se guarda como Decimal con 2 decimales (sin errores de float)."""
        from app.services.venta_service import LineaVenta
        run_venta(venta_service,
                  lineas=[LineaVenta(1, 3, 'ENTREGA')],
                  productos_map={1: make_gaseosa(precio_venta=23.10)})
        kwargs = venta_service._mov_repo.crear_factura.call_args[1]
        assert isinstance(kwargs['total'], Decimal)
        assert kwargs['subtotal'] == Decimal('69.30')
        assert kwargs['iva_monto'] == Decimal('10.40')   # 69.30 * 15% = 10.395 -> 10.40
        assert kwargs['total'] == Decimal('79.70')


# -----------------------------------------------------------------------------
# VALIDACIONES ANTES DE ESCRIBIR
# -----------------------------------------------------------------------------

class TestValidacionesPrevias:

    def test_credito_excedido_no_escribe_nada(self, venta_service):
        from app.services.venta_service import LineaVenta
        venta_service._cli_repo.obtener_cliente_por_id.return_value = \
            make_cliente(saldo_dinero=4800.0, limite_credito_dinero=5000.0)
        venta_service._inv_repo.obtener_producto_por_id.return_value = make_gaseosa(stock=100)
        with pytest.raises(ValueError, match="monetario excedido"):
            venta_service.procesar_venta(1, 1, None, [LineaVenta(1, 10, 'ENTREGA')], metodo_pago='Crédito')
        venta_service._mov_repo.crear_movimiento.assert_not_called()

    def test_stock_se_suma_entre_lineas_repetidas(self, venta_service):
        """Dos líneas de 3 unidades con stock 5 deben rechazarse (total 6)."""
        from app.services.venta_service import LineaVenta
        venta_service._cli_repo.obtener_cliente_por_id.return_value = make_cliente()
        venta_service._inv_repo.obtener_producto_por_id.return_value = make_gaseosa(stock=5)
        with pytest.raises(ValueError, match="Solicitado: 6"):
            venta_service.procesar_venta(1, 1, None, [LineaVenta(1, 3), LineaVenta(1, 3)])
        venta_service._mov_repo.crear_movimiento.assert_not_called()

    def test_tipo_operacion_invalido(self, venta_service):
        from app.services.venta_service import LineaVenta
        venta_service._cli_repo.obtener_cliente_por_id.return_value = make_cliente()
        venta_service._inv_repo.obtener_producto_por_id.return_value = make_gaseosa()
        with pytest.raises(ValueError, match="Tipo de operación no válido"):
            venta_service.procesar_venta(1, 1, None, [LineaVenta(1, 1, 'REGALO')])

    def test_metodo_pago_invalido(self, venta_service):
        from app.services.venta_service import LineaVenta
        venta_service._cli_repo.obtener_cliente_por_id.return_value = make_cliente()
        with pytest.raises(ValueError, match="Método de pago no válido"):
            venta_service.procesar_venta(1, 1, None, [LineaVenta(1, 1)], metodo_pago='Bitcoin')

    def test_producto_inactivo(self, venta_service):
        from app.services.venta_service import LineaVenta
        venta_service._cli_repo.obtener_cliente_por_id.return_value = make_cliente()
        prod = make_gaseosa()
        prod['estado'] = 0
        venta_service._inv_repo.obtener_producto_por_id.return_value = prod
        with pytest.raises(ValueError, match="inactivo"):
            venta_service.procesar_venta(1, 1, None, [LineaVenta(1, 1)])


# -----------------------------------------------------------------------------
# RECOLECCIONES
# -----------------------------------------------------------------------------

class TestRecoleccion:

    def test_recoleccion_sola_es_tipo_recoleccion_sin_factura(self, venta_service):
        from app.services.venta_service import LineaVenta
        r = run_venta(
            venta_service,
            lineas=[LineaVenta(10, 5, 'RECOLECCION')],
            cliente=make_cliente(saldo_envases=10),
            productos_map={10: make_envase()},
        )
        kwargs = venta_service._mov_repo.crear_movimiento.call_args[1]
        assert kwargs['tipo_movimiento'] == 'RECOLECCION'
        venta_service._mov_repo.crear_factura.assert_not_called()
        assert r.numero_factura is None and r.total == 0

    def test_venta_con_recoleccion_es_tipo_venta(self, venta_service):
        from app.services.venta_service import LineaVenta
        run_venta(
            venta_service,
            lineas=[LineaVenta(1, 2, 'ENTREGA'), LineaVenta(10, 2, 'RECOLECCION')],
            cliente=make_cliente(saldo_envases=10),
            productos_map={1: make_gaseosa(), 10: make_envase()},
        )
        assert venta_service._mov_repo.crear_movimiento.call_args[1]['tipo_movimiento'] == 'VENTA'
        venta_service._mov_repo.crear_factura.assert_called_once()


# -----------------------------------------------------------------------------
# ANULACIÓN DE FACTURAS
# -----------------------------------------------------------------------------

class TestAnulacion:

    def _servicio(self, factura, detalles):
        from app.services.factura_service import FacturaService
        svc = FacturaService(MagicMock())
        svc._repo = MagicMock()
        svc._mov_repo = MagicMock()
        svc._repo.obtener_factura_por_id.return_value = factura
        svc._repo.actualizar_estado_factura.return_value = True
        svc._mov_repo.obtener_movimiento_por_id.return_value = {'id_movimiento': 7, 'id_cliente': 3}
        svc._mov_repo.obtener_detalles_movimiento.return_value = detalles
        svc._mov_repo.actualizar_stock_producto.return_value = 50
        return svc

    def test_anular_revierte_stock_envases_y_deuda(self):
        factura = {'id_factura': 1, 'id_movimiento': 7, 'numero_factura': 'B-001-00010',
                   'estado': 'EMITIDA', 'metodo_pago': 'Crédito', 'total': 115.0}
        detalles = [
            {'id_producto': 1, 'producto_nombre': 'Coca', 'cantidad': 4, 'tipo_operacion': 'ENTREGA',
             'categoria_nombre': 'Gaseosa', 'valor_garantia_envase': 10.0},
            {'id_producto': 10, 'producto_nombre': 'Envase', 'cantidad': 2, 'tipo_operacion': 'RECOLECCION',
             'categoria_nombre': 'Envase Retornable', 'valor_garantia_envase': 10.0},
        ]
        svc = self._servicio(factura, detalles)
        svc.anular_factura(1, 'Error de digitación', id_usuario=1)

        svc._mov_repo.actualizar_stock_producto.assert_has_calls([
            call(id_producto=1, cantidad=4, tipo_operacion='RECOLECCION'),   # vuelve a bodega
            call(id_producto=10, cantidad=2, tipo_operacion='ENTREGA'),      # sale de bodega
        ])
        tipos_kardex = [c[1]['tipo_movimiento'] for c in svc._mov_repo.crear_kardex.call_args_list]
        assert tipos_kardex == ['ENTRADA', 'SALIDA']
        svc._mov_repo.actualizar_saldo_envases_cliente.assert_has_calls([
            call(id_cliente=3, cantidad=4, tipo_operacion='RECOLECCION'),
            call(id_cliente=3, cantidad=2, tipo_operacion='ENTREGA'),
        ])
        svc._mov_repo.actualizar_saldo_dinero_cliente.assert_called_once_with(3, -115.0)
        svc._mov_repo.actualizar_estado_movimiento.assert_called_once_with(7, 'ANULADO')

    def test_anular_contado_no_toca_deuda(self):
        factura = {'id_factura': 1, 'id_movimiento': 7, 'numero_factura': 'B-001-00011',
                   'estado': 'EMITIDA', 'metodo_pago': 'Efectivo', 'total': 50.0}
        svc = self._servicio(factura, [])
        svc.anular_factura(1, 'Cliente devolvió', id_usuario=1)
        svc._mov_repo.actualizar_saldo_dinero_cliente.assert_not_called()

    def test_no_se_anula_dos_veces(self):
        factura = {'id_factura': 1, 'id_movimiento': 7, 'numero_factura': 'B-001-00012',
                   'estado': 'ANULADA', 'metodo_pago': 'Efectivo', 'total': 50.0}
        svc = self._servicio(factura, [])
        with pytest.raises(ValueError, match="ya se encuentra anulada"):
            svc.anular_factura(1, 'Otra vez', id_usuario=1)


# -----------------------------------------------------------------------------
# ABONOS
# -----------------------------------------------------------------------------

class TestAbonos:

    def _servicio(self, saldo_dinero):
        from app.services.cliente_service import ClienteService
        svc = ClienteService(MagicMock())
        svc._repo = MagicMock()
        svc._repo.obtener_cliente_por_id.return_value = {
            'id_cliente': 3, 'nombre_comercial': 'Pulpería', 'saldo_dinero': saldo_dinero}
        svc._repo.descontar_saldo_dinero.return_value = True
        svc._repo.registrar_pago.return_value = 1
        return svc

    def test_abono_valido_descuenta_y_registra(self):
        svc = self._servicio(450.0)
        res = svc.registrar_abono(3, 1, '200', 'Efectivo')
        svc._repo.descontar_saldo_dinero.assert_called_once_with(3, Decimal('200.00'))
        svc._repo.registrar_pago.assert_called_once()
        assert res['saldo_restante'] == pytest.approx(250.0)

    @pytest.mark.parametrize("monto, mensaje", [
        ('0', 'mayor que cero'), ('-5', 'mayor que cero'), ('abc', 'no es un número'),
        ('500', 'mayor que la deuda'),
    ])
    def test_abono_invalido(self, monto, mensaje):
        svc = self._servicio(450.0)
        with pytest.raises(ValueError, match=mensaje):
            svc.registrar_abono(3, 1, monto, 'Efectivo')
        svc._repo.descontar_saldo_dinero.assert_not_called()

    def test_sin_deuda(self):
        svc = self._servicio(0)
        with pytest.raises(ValueError, match="no tiene deuda"):
            svc.registrar_abono(3, 1, '10', 'Efectivo')


# -----------------------------------------------------------------------------
# ENTREGA DEL CHOFER: monto cobrado
# -----------------------------------------------------------------------------

class TestMontoChofer:

    def _servicio(self, total):
        from app.services.ruta_service import RutaService
        from app.services.venta_service import ResultadoVenta
        svc = RutaService(MagicMock())
        svc._ruta_repo = MagicMock()
        svc._venta_svc = MagicMock()
        svc._ruta_repo.obtener_ruta_activa.return_value = {'id_ruta': 1, 'id_vehiculo': 2}
        svc._ruta_repo.registrar_entrega_en_ruta.return_value = 9
        svc._venta_svc.procesar_venta.return_value = ResultadoVenta(5, 1, 'B-001-00001', 100, 15, total, 0, 0)
        return svc

    def test_monto_mayor_al_total_se_rechaza(self):
        svc = self._servicio(115.0)
        with pytest.raises(ValueError, match="no puede ser mayor"):
            svc.registrar_entrega(1, 3, 2, [], 'Efectivo', 200.0)

    def test_credito_registra_monto_cero(self):
        svc = self._servicio(115.0)
        svc.registrar_entrega(1, 3, 2, [], 'Crédito', 115.0)
        assert svc._ruta_repo.registrar_entrega_en_ruta.call_args[1]['monto_cobrado'] == 0.0
