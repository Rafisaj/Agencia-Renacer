# =============================================================================
# tests/test_seguridad_web.py - Permisos por rol, CSRF y login
#
# Usa el cliente de pruebas de Flask. Las rutas protegidas responden 403
# ANTES de tocar la base de datos, así que no se necesita SQL Server.
# =============================================================================

import pytest
from unittest.mock import patch, MagicMock

from app import create_app


def _sesion(cliente, rol):
    with cliente.session_transaction() as s:
        s['usuario'] = {'id_usuario': 99, 'nombre_usuario': 'prueba',
                        'nombre_completo': 'Usuario Prueba', 'id_rol': 1, 'nombre_rol': rol}


@pytest.fixture
def cliente():
    app = create_app('testing')           # CSRF desactivado solo en pruebas
    return app.test_client()


@pytest.fixture
def cliente_csrf():
    app = create_app('development')       # CSRF activo, igual que en uso real
    app.config['TESTING'] = True
    return app.test_client()


# -----------------------------------------------------------------------------
# PERMISOS POR ROL
# -----------------------------------------------------------------------------

@pytest.mark.parametrize("rol, metodo, url", [
    ('Chofer',    'GET',  '/ventas/nueva'),
    ('Chofer',    'POST', '/ventas/procesar'),
    ('Chofer',    'GET',  '/clientes/'),
    ('Chofer',    'GET',  '/facturas/'),
    ('Bodeguero', 'GET',  '/ventas/nueva'),
    ('Bodeguero', 'POST', '/clientes/eliminar/1'),
    ('Bodeguero', 'GET',  '/reportes/ventas_dia'),
    ('Vendedor',  'POST', '/facturas/anular/1'),
    ('Vendedor',  'POST', '/clientes/eliminar/1'),
    ('Vendedor',  'POST', '/productos/eliminar/1'),
    ('Vendedor',  'GET',  '/productos/nuevo'),
    ('Vendedor',  'GET',  '/reportes/inventario'),
    ('Vendedor',  'GET',  '/admin/usuarios'),
    ('Admin',     'GET',  '/chofer/'),
])
def test_rol_sin_permiso_recibe_403(cliente, rol, metodo, url):
    _sesion(cliente, rol)
    resp = cliente.open(url, method=metodo)
    assert resp.status_code == 403


def test_sin_sesion_redirige_al_login(cliente):
    resp = cliente.get('/ventas/nueva')
    assert resp.status_code == 302
    assert '/auth/login' in resp.headers['Location']


# -----------------------------------------------------------------------------
# CSRF
# -----------------------------------------------------------------------------

def test_post_sin_token_csrf_es_rechazado(cliente_csrf):
    _sesion(cliente_csrf, 'Vendedor')
    with patch('app.routes.ventas_routes.VentaService') as servicio:
        resp = cliente_csrf.post('/ventas/procesar', json={'id_cliente': 1, 'items': []})
        servicio.assert_not_called()          # la venta nunca llega al servicio
    assert resp.status_code == 400


def test_logout_solo_por_post(cliente):
    _sesion(cliente, 'Admin')
    assert cliente.get('/auth/logout').status_code == 405
    assert cliente.post('/auth/logout').status_code == 302


# -----------------------------------------------------------------------------
# LOGIN: bloqueo por intentos fallidos y redirección segura
# -----------------------------------------------------------------------------

def test_bloqueo_tras_cinco_intentos_fallidos(cliente):
    from app.routes import auth_routes
    auth_routes._intentos_fallidos.clear()
    with patch('app.routes.auth_routes.AuthService') as servicio, \
         patch('app.routes.auth_routes.get_db_cursor') as cursor_bd:
        cursor_bd.return_value.__enter__.return_value = (MagicMock(), MagicMock())
        servicio.return_value.autenticar.return_value = None
        for _ in range(5):
            assert cliente.post('/auth/login', data={'username': 'x', 'password': 'malo'}).status_code == 401
        resp = cliente.post('/auth/login', data={'username': 'x', 'password': 'malo'})
    assert resp.status_code == 429
    auth_routes._intentos_fallidos.clear()


def test_redireccion_externa_no_permitida(cliente):
    from app.routes import auth_routes
    from types import SimpleNamespace
    usuario = SimpleNamespace(nombre_completo='Admin', nombre_rol='Admin',
                              to_dict=lambda: {'id_usuario': 1, 'nombre_usuario': 'admin',
                                               'id_rol': 1, 'nombre_rol': 'Admin',
                                               'nombre_completo': 'Admin'})
    with cliente.session_transaction() as s:
        s['next_url'] = 'https://sitio-malicioso.com/robar'
    with patch('app.routes.auth_routes.AuthService') as servicio, \
         patch('app.routes.auth_routes.get_db_cursor') as cursor_bd:
        cursor_bd.return_value.__enter__.return_value = (MagicMock(), MagicMock())
        servicio.return_value.autenticar.return_value = usuario
        resp = cliente.post('/auth/login', data={'username': 'admin', 'password': 'ok'})
    assert resp.status_code == 302
    assert 'sitio-malicioso' not in resp.headers['Location']
    auth_routes._intentos_fallidos.clear()
