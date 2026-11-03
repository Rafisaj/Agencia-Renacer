# =============================================================================
# tests/test_venta_service.py - Suite de Pruebas Unitarias para VentaService
#
# Auditoría QA Senior - Agencia Renacer
# Estrategia: Mocking completo de BD — NO requiere SQL Server activo.
# Ejecutar con: cd "Agencia Renacer" && python -m pytest tests/ -v --tb=short
# =============================================================================

import pytest
from unittest.mock import MagicMock, patch


# ─────────────────────────────────────────────────────────────────
# FIXTURES
# ─────────────────────────────────────────────────────────────────

@pytest.fixture
def mock_cursor():
    return MagicMock()


@pytest.fixture
def venta_service(mock_cursor):
    from app.services.venta_service import VentaService
    service = VentaService(mock_cursor)
    service._mov_repo = MagicMock()
    service._cli_repo = MagicMock()
    service._inv_repo = MagicMock()
    return service


# ─────────────────────────────────────────────────────────────────
# HELPERS / FÁBRICAS DE DATOS
# ─────────────────────────────────────────────────────────────────

def make_cliente(id_cliente=1, nombre="Pulperia El Sol", estado=True,
                 saldo_envases=5, limite_credito_envases=20,
                 saldo_dinero=0.0, limite_credito_dinero=5000.0):
    return {
        'id_cliente': id_cliente,
        'nombre_comercial': nombre,
        'estado': 1 if estado else 0,
        'saldo_envases': saldo_envases,
        'limite_credito_envases': limite_credito_envases,
        'saldo_dinero': saldo_dinero,
        'limite_credito_dinero': limite_credito_dinero,
    }


def make_gaseosa(id_producto=1, precio_venta=35.0, stock=50):
    return {
        'id_producto': id_producto,
        'nombre': 'Pepsi 1L',
        'codigo': 'GAS-001',
        'categoria_nombre': 'Gaseosa',
        'precio_venta': precio_venta,
        'precio_costo': 28.0,
        'valor_garantia_envase': 0,
        'stock_bodega': stock,
        'estado': 1,
    }


def make_envase(id_producto=10, stock=100):
    return {
        'id_producto': id_producto,
        'nombre': 'Envase Retornable 1L',
        'codigo': 'ENV-010',
        'categoria_nombre': 'Envase Retornable',
        'precio_venta': 0.0,
        'precio_costo': 0.0,
        'valor_garantia_envase': 15.0,
        'stock_bodega': stock,
        'estado': 1,
    }


def setup_escritura(svc, mov_id=99):
    """Configura los mocks de escritura para una transacción exitosa."""
    svc._mov_repo.crear_movimiento.return_value = mov_id
    svc._mov_repo.crear_detalle_movimiento.return_value = 1
    svc._mov_repo.actualizar_stock_producto.return_value = 45
    svc._mov_repo.crear_kardex.return_value = 1
    svc._mov_repo.crear_factura.return_value = 55


def run_venta(svc, lineas, cliente=None, productos_map=None, metodo_pago='Efectivo'):
    """Helper: ejecuta procesar_venta con mocks completos."""
    svc._cli_repo.obtener_cliente_por_id.return_value = cliente or make_cliente()
    svc._inv_repo.obtener_producto_por_id.side_effect = lambda pid: productos_map.get(pid, None)
    setup_escritura(svc)
    with patch('app.services.venta_service.FacturaRepository') as MockFR:
        MockFR.return_value.obtener_siguiente_correlativo_y_bloquear.return_value = ('B-001-00001', 1)
        return svc.procesar_venta(
            id_cliente=1, id_usuario=1, id_vehiculo=None,
            lineas=lineas, metodo_pago=metodo_pago
        )


# =============================================================================
# MISIÓN 1-A: ESTRÉS TRANSACCIONAL — Atomicidad
# =============================================================================

class TestAtomicidad:

    def test_stock_insuf_no_inserta_movimiento(self, venta_service):
        """
        BUG CRITICO: Si el stock es insuficiente, NO debe insertarse ningún
        registro en BD (crear_movimiento no debe ser llamado).
        """
        from app.services.venta_service import LineaVenta
        venta_service._cli_repo.obtener_cliente_por_id.return_value = make_cliente()
        venta_service._inv_repo.obtener_producto_por_id.return_value = make_gaseosa(stock=2)
        lineas = [LineaVenta(id_producto=1, cantidad=10, tipo_operacion='ENTREGA', precio_unitario=35.0)]

        with pytest.raises(ValueError, match="Stock insuficiente"):
            venta_service.procesar_venta(id_cliente=1, id_usuario=1, id_vehiculo=None, lineas=lineas)

        # CRÍTICO: Ninguna inserción antes de la validación
        venta_service._mov_repo.crear_movimiento.assert_not_called()

    def test_cliente_inactivo_bloquea(self, venta_service):
        from app.services.venta_service import LineaVenta
        venta_service._cli_repo.obtener_cliente_por_id.return_value = make_cliente(estado=False)
        venta_service._inv_repo.obtener_producto_por_id.return_value = make_gaseosa()

        with pytest.raises(ValueError, match="inactivo"):
            venta_service.procesar_venta(
                id_cliente=1, id_usuario=1, id_vehiculo=None,
                lineas=[LineaVenta(id_producto=1, cantidad=1, tipo_operacion='ENTREGA')]
            )

    def test_lista_vacia_bloquea(self, venta_service):
        with pytest.raises(ValueError, match="al menos un producto"):
            venta_service.procesar_venta(
                id_cliente=1, id_usuario=1, id_vehiculo=None, lineas=[]
            )

    def test_cantidad_negativa_bloquea(self, venta_service):
        from app.services.venta_service import LineaVenta
        venta_service._cli_repo.obtener_cliente_por_id.return_value = make_cliente()
        venta_service._inv_repo.obtener_producto_por_id.return_value = make_gaseosa()

        with pytest.raises(ValueError, match="mayor a 0"):
            venta_service.procesar_venta(
                id_cliente=1, id_usuario=1, id_vehiculo=None,
                lineas=[LineaVenta(id_producto=1, cantidad=-5, tipo_operacion='ENTREGA')]
            )


# =============================================================================
# MISIÓN 1-B: CÁLCULO FISCAL DGI — IVA 15% solo sobre gaseosas
# =============================================================================

class TestIVAYRetornables:

    def test_solo_gaseosas_generan_iva(self, venta_service):
        """
        2 Pepsi x C$35 + 2 Envases préstamo
        Esperado: Subtotal=70, IVA=10.50, Total=80.50
        Envases NO suman al subtotal monetario.
        """
        from app.services.venta_service import LineaVenta
        resultado = run_venta(
            venta_service,
            lineas=[
                LineaVenta(id_producto=1, cantidad=2, tipo_operacion='ENTREGA', precio_unitario=35.0),
                LineaVenta(id_producto=10, cantidad=2, tipo_operacion='ENTREGA', precio_unitario=0.0),
            ],
            productos_map={1: make_gaseosa(), 10: make_envase()}
        )
        assert resultado.subtotal == pytest.approx(70.0, abs=0.01)
        assert resultado.iva == pytest.approx(10.50, abs=0.01)
        assert resultado.total == pytest.approx(80.50, abs=0.01)

    def test_recoleccion_no_genera_cargo(self, venta_service):
        """
        5 envases recolectados: subtotal=0, IVA=0, total=0.
        """
        from app.services.venta_service import LineaVenta
        resultado = run_venta(
            venta_service,
            lineas=[LineaVenta(id_producto=10, cantidad=5, tipo_operacion='RECOLECCION')],
            cliente=make_cliente(saldo_envases=10),
            productos_map={10: make_envase()}
        )
        assert resultado.subtotal == pytest.approx(0.0)
        assert resultado.iva == pytest.approx(0.0)
        assert resultado.total == pytest.approx(0.0)

    def test_venta_mixta_tipica_agencia(self, venta_service):
        """
        24 Pepsi x 35 + 24 Envases entrega + 12 Envases recolectados
        Subtotal = 840, IVA = 126, Total = 966
        """
        from app.services.venta_service import LineaVenta
        resultado = run_venta(
            venta_service,
            lineas=[
                LineaVenta(id_producto=1, cantidad=24, tipo_operacion='ENTREGA', precio_unitario=35.0),
                LineaVenta(id_producto=10, cantidad=24, tipo_operacion='ENTREGA'),
                LineaVenta(id_producto=10, cantidad=12, tipo_operacion='RECOLECCION'),
            ],
            cliente=make_cliente(saldo_envases=15, limite_credito_envases=100),
            productos_map={1: make_gaseosa(stock=100), 10: make_envase(stock=200)}
        )
        assert resultado.subtotal == pytest.approx(840.0, abs=0.01)
        assert resultado.iva == pytest.approx(126.0, abs=0.01)
        assert resultado.total == pytest.approx(966.0, abs=0.01)
        assert resultado.envases_entregados == 24
        assert resultado.envases_recolectados == 12


# =============================================================================
# MISIÓN 1-D: LÍMITES DE CRÉDITO
# =============================================================================

class TestLimites:

    def test_envases_excedido_bloquea(self, venta_service):
        """
        Cliente 18/20 envases, pide 5 más → 23 > 20 → debe bloquearse.
        """
        from app.services.venta_service import LineaVenta
        venta_service._cli_repo.obtener_cliente_por_id.return_value = \
            make_cliente(saldo_envases=18, limite_credito_envases=20)
        venta_service._inv_repo.obtener_producto_por_id.return_value = make_envase(stock=100)

        with pytest.raises(ValueError, match="excedido"):
            venta_service.procesar_venta(
                id_cliente=1, id_usuario=1, id_vehiculo=None,
                lineas=[LineaVenta(id_producto=10, cantidad=5, tipo_operacion='ENTREGA')]
            )

    def test_limite_exacto_permite(self, venta_service):
        """
        Cliente 15/20 envases, pide exactamente 5 → 20 == 20 → debe PERMITIRSE.
        """
        from app.services.venta_service import LineaVenta
        venta_service._cli_repo.obtener_cliente_por_id.return_value = \
            make_cliente(saldo_envases=15, limite_credito_envases=20)
        venta_service._inv_repo.obtener_producto_por_id.return_value = make_envase(stock=100)
        setup_escritura(venta_service)

        with patch('app.services.venta_service.FacturaRepository') as MockFR:
            MockFR.return_value.obtener_siguiente_correlativo_y_bloquear.return_value = ('B-001-00001', 1)
            resultado = venta_service.procesar_venta(
                id_cliente=1, id_usuario=1, id_vehiculo=None,
                lineas=[LineaVenta(id_producto=10, cantidad=5, tipo_operacion='ENTREGA')]
            )
        assert resultado.envases_entregados == 5

    def test_sin_limite_permite_cualquier_cantidad(self, venta_service):
        """limite_credito_envases = 0 significa sin límite."""
        from app.services.venta_service import LineaVenta
        venta_service._cli_repo.obtener_cliente_por_id.return_value = \
            make_cliente(saldo_envases=50, limite_credito_envases=0)
        venta_service._inv_repo.obtener_producto_por_id.return_value = make_envase(stock=500)
        setup_escritura(venta_service)

        with patch('app.services.venta_service.FacturaRepository') as MockFR:
            MockFR.return_value.obtener_siguiente_correlativo_y_bloquear.return_value = ('B-001-00001', 1)
            resultado = venta_service.procesar_venta(
                id_cliente=1, id_usuario=1, id_vehiculo=None,
                lineas=[LineaVenta(id_producto=10, cantidad=200, tipo_operacion='ENTREGA')]
            )
        assert resultado.envases_entregados == 200

    def test_credito_dinero_excedido(self, venta_service):
        """
        Deuda actual C$4800 + C$402.50 (10 Pepsi con IVA) = C$5202.50 > C$5000 → bloquear.
        """
        from app.services.venta_service import LineaVenta
        venta_service._cli_repo.obtener_cliente_por_id.return_value = \
            make_cliente(saldo_dinero=4800.0, limite_credito_dinero=5000.0)
        venta_service._inv_repo.obtener_producto_por_id.return_value = make_gaseosa(stock=100)
        setup_escritura(venta_service)

        with patch('app.services.venta_service.FacturaRepository') as MockFR:
            MockFR.return_value.obtener_siguiente_correlativo_y_bloquear.return_value = ('B-001-00001', 1)
            with pytest.raises(ValueError, match="monetario excedido"):
                venta_service.procesar_venta(
                    id_cliente=1, id_usuario=1, id_vehiculo=None,
                    lineas=[LineaVenta(id_producto=1, cantidad=10, tipo_operacion='ENTREGA', precio_unitario=35.0)],
                    metodo_pago='Credito'
                )


# =============================================================================
# MISIÓN 1-B: ACTUALIZACIÓN DE SALDOS EN BD
# =============================================================================

class TestActualizacionSaldos:

    def test_repo_llamado_con_entrega(self, venta_service):
        """Verifica parámetros exactos para actualizar_saldo_envases en ENTREGA."""
        from app.services.venta_service import LineaVenta
        venta_service._cli_repo.obtener_cliente_por_id.return_value = make_cliente(saldo_envases=5)
        venta_service._inv_repo.obtener_producto_por_id.return_value = make_envase(stock=100)
        setup_escritura(venta_service)

        with patch('app.services.venta_service.FacturaRepository') as MockFR:
            MockFR.return_value.obtener_siguiente_correlativo_y_bloquear.return_value = ('B-001-00001', 1)
            venta_service.procesar_venta(
                id_cliente=1, id_usuario=1, id_vehiculo=None,
                lineas=[LineaVenta(id_producto=10, cantidad=3, tipo_operacion='ENTREGA')]
            )

        venta_service._mov_repo.actualizar_saldo_envases_cliente.assert_called_once_with(
            id_cliente=1, cantidad=3, tipo_operacion='ENTREGA'
        )

    def test_repo_llamado_con_recoleccion(self, venta_service):
        """Verifica parámetros exactos para actualizar_saldo_envases en RECOLECCION."""
        from app.services.venta_service import LineaVenta
        venta_service._cli_repo.obtener_cliente_por_id.return_value = make_cliente(saldo_envases=10)
        venta_service._inv_repo.obtener_producto_por_id.return_value = make_envase(stock=50)
        setup_escritura(venta_service)

        with patch('app.services.venta_service.FacturaRepository') as MockFR:
            MockFR.return_value.obtener_siguiente_correlativo_y_bloquear.return_value = ('B-001-00001', 1)
            venta_service.procesar_venta(
                id_cliente=1, id_usuario=1, id_vehiculo=None,
                lineas=[LineaVenta(id_producto=10, cantidad=4, tipo_operacion='RECOLECCION')]
            )

        venta_service._mov_repo.actualizar_saldo_envases_cliente.assert_called_once_with(
            id_cliente=1, cantidad=4, tipo_operacion='RECOLECCION'
        )

    def test_kardex_tipo_salida_en_entrega(self, venta_service):
        """Kardex debe registrar tipo SALIDA cuando se entrega un producto."""
        from app.services.venta_service import LineaVenta
        venta_service._cli_repo.obtener_cliente_por_id.return_value = make_cliente()
        venta_service._inv_repo.obtener_producto_por_id.return_value = make_gaseosa(stock=50)
        setup_escritura(venta_service)

        with patch('app.services.venta_service.FacturaRepository') as MockFR:
            MockFR.return_value.obtener_siguiente_correlativo_y_bloquear.return_value = ('B-001-00001', 1)
            venta_service.procesar_venta(
                id_cliente=1, id_usuario=1, id_vehiculo=None,
                lineas=[LineaVenta(id_producto=1, cantidad=3, tipo_operacion='ENTREGA', precio_unitario=35.0)]
            )

        kwargs = venta_service._mov_repo.crear_kardex.call_args[1]
        assert kwargs['tipo_movimiento'] == 'SALIDA'
        assert kwargs['cantidad'] == 3


# =============================================================================
# MISIÓN 2-A: ANTI SQL-INJECTION
# =============================================================================

class TestSQLInjection:

    def _check_no_concat(self, cls):
        import inspect
        src = inspect.getsource(cls)
        patrones_peligrosos = [
            'f"SELECT', "f'SELECT",
            'f"INSERT', "f'INSERT",
            'f"UPDATE', "f'UPDATE",
            'f"DELETE', "f'DELETE",
        ]
        for patron in patrones_peligrosos:
            assert patron not in src, \
                f"VULNERABILIDAD SQL INJECTION en {cls.__name__}: se encontró '{patron}'"

    def test_cliente_repo_parametrizado(self):
        from app.repositories.cliente_repo import ClienteRepository
        self._check_no_concat(ClienteRepository)

    def test_inventario_repo_parametrizado(self):
        from app.repositories.inventario_repo import InventarioRepository
        self._check_no_concat(InventarioRepository)

    def test_movimiento_repo_parametrizado(self):
        from app.repositories.movimiento_repo import MovimientoRepository
        self._check_no_concat(MovimientoRepository)

    def test_factura_repo_parametrizado(self):
        from app.repositories.factura_repo import FacturaRepository
        self._check_no_concat(FacturaRepository)


# =============================================================================
# MISIÓN 2-B: SEGURIDAD DE CONTRASEÑAS
# =============================================================================

class TestSeguridad:

    def test_werkzeug_hash_en_auth_service(self):
        import inspect
        from app.services.auth_service import AuthService
        src = inspect.getsource(AuthService)
        assert 'generate_password_hash' in src, "Debe usar generate_password_hash de werkzeug"
        assert 'check_password_hash' in src, "Debe usar check_password_hash de werkzeug"

    def test_password_incorrecto_retorna_none(self):
        from werkzeug.security import generate_password_hash
        from app.services.auth_service import AuthService
        svc = AuthService(MagicMock())
        svc._usuario_repo = MagicMock()
        u = MagicMock()
        u.password_hash = generate_password_hash("password_correcto")
        svc._usuario_repo.obtener_por_username.return_value = u
        assert svc.autenticar("admin", "password_INCORRECTO") is None

    def test_password_correcto_retorna_usuario(self):
        from werkzeug.security import generate_password_hash
        from app.services.auth_service import AuthService
        svc = AuthService(MagicMock())
        svc._usuario_repo = MagicMock()
        u = MagicMock()
        u.password_hash = generate_password_hash("MiPassword123")
        svc._usuario_repo.obtener_por_username.return_value = u
        assert svc.autenticar("admin", "MiPassword123") is not None


# =============================================================================
# MISIÓN 2-C: GESTIÓN DE CONEXIONES (finally always closes)
# =============================================================================

class TestConexiones:

    def test_cursor_y_conexion_cerrados_en_excepcion(self):
        """
        Simula error de SQL y verifica que cursor.close() y conn.close()
        son llamados en el bloque finally, incluso con excepción.
        """
        import pyodbc
        mock_conn = MagicMock()
        mock_cursor = MagicMock()
        mock_conn.cursor.return_value = mock_cursor
        mock_cursor.execute.side_effect = pyodbc.Error("Simulacion error SQL")

        with patch('app.utils.db_connection.get_db_connection', return_value=mock_conn):
            from app.utils.db_connection import get_db_cursor
            with pytest.raises(pyodbc.Error):
                with get_db_cursor(commit=True) as (conn, cursor):
                    cursor.execute("SELECT 1")

        mock_conn.rollback.assert_called_once()
        mock_cursor.close.assert_called_once()
        mock_conn.close.assert_called_once()

    def test_commit_solo_en_exito(self):
        """COMMIT solo cuando no hay excepciones."""
        mock_conn = MagicMock()
        mock_cursor = MagicMock()
        mock_conn.cursor.return_value = mock_cursor

        with patch('app.utils.db_connection.get_db_connection', return_value=mock_conn):
            from app.utils.db_connection import get_db_cursor
            with get_db_cursor(commit=True) as (conn, cursor):
                pass  # Sin errores

        mock_conn.commit.assert_called_once()
        mock_conn.rollback.assert_not_called()


# =============================================================================

if __name__ == '__main__':
    pytest.main([__file__, '-v', '--tb=short'])
