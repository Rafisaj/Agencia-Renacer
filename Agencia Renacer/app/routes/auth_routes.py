# =============================================================================
# app/routes/auth_routes.py - Blueprint de Autenticación (FASE 2 - COMPLETO)
#
# PRINCIPIO S (SRP): Solo recibe peticiones HTTP de login/logout.
#   - NO contiene lógica de hashing ni verificación de contraseñas.
#   - NO ejecuta SQL directamente.
#   - Delega TODO a AuthService.
#
# FLUJO DE INYECCIÓN DE DEPENDENCIAS:
#   POST /auth/login
#     → extrae form data
#     → abre get_db_cursor()
#     → instancia AuthService(cursor)
#     → llama auth_service.autenticar(username, password)
#     → si exitoso: guarda en flask.session y redirige al dashboard
#     → si falla: muestra error con flash
# =============================================================================

import logging
from datetime import datetime, timedelta
from urllib.parse import urlparse
from flask import (
    Blueprint, render_template, request, redirect,
    url_for, session, flash, current_app
)

from app.utils.db_connection import get_db_cursor
from app.services.auth_service import AuthService

logger = logging.getLogger(__name__)

auth_bp = Blueprint('auth', __name__)

# ---------------------------------------------------------------------------
# Límite de intentos fallidos (protección contra fuerza bruta)
# Se guarda en memoria: suficiente para una instalación local de un solo proceso.
# ---------------------------------------------------------------------------
MAX_INTENTOS = 5
BLOQUEO = timedelta(minutes=5)
_intentos_fallidos = {}  # clave -> (cantidad, fecha_del_primer_fallo)


def _clave_intentos(username: str) -> str:
    return f"{request.remote_addr}|{username.lower()}"


def _esta_bloqueado(username: str) -> bool:
    registro = _intentos_fallidos.get(_clave_intentos(username))
    if not registro:
        return False
    cantidad, desde = registro
    if datetime.now() - desde > BLOQUEO:
        _intentos_fallidos.pop(_clave_intentos(username), None)
        return False
    return cantidad >= MAX_INTENTOS


def _registrar_fallo(username: str) -> None:
    clave = _clave_intentos(username)
    cantidad, desde = _intentos_fallidos.get(clave, (0, datetime.now()))
    _intentos_fallidos[clave] = (cantidad + 1, desde)


def _url_interna(url: str) -> bool:
    """Evita redirecciones a sitios externos después del login."""
    if not url:
        return False
    destino = urlparse(url)
    return destino.netloc in ('', request.host) and destino.scheme in ('', 'http', 'https')


# ---------------------------------------------------------------------------
# RUTA: Login GET / POST
# ---------------------------------------------------------------------------

@auth_bp.route('/login', methods=['GET', 'POST'])
def login():
    """
    GET:  Muestra el formulario de inicio de sesión.
    POST: Procesa las credenciales y crea la sesión si son válidas.
    """

    # Si ya hay sesión activa, redirigir al dashboard directamente
    if session.get('usuario'):
        return redirect(url_for('dashboard.index'))

    if request.method == 'POST':
        username = request.form.get('username', '').strip()
        password = request.form.get('password', '')

        # Validación de campos vacíos (UI-level)
        if not username or not password:
            flash('Por favor complete todos los campos.', 'warning')
            return render_template('auth/login.html'), 400

        if _esta_bloqueado(username):
            flash(
                f'Demasiados intentos fallidos. Espere {int(BLOQUEO.total_seconds() // 60)} '
                'minutos e intente de nuevo.', 'danger'
            )
            logger.warning(f"Login bloqueado temporalmente para '{username}' desde {request.remote_addr}")
            return render_template('auth/login.html'), 429

        # --- Inyección de dependencias + autenticación ---
        try:
            with get_db_cursor() as (conn, cursor):
                # DIP: ruta no sabe nada de SQL ni hashing,
                # solo llama al servicio con el cursor inyectado.
                auth_service = AuthService(cursor)
                usuario = auth_service.autenticar(username, password)

        except Exception as e:
            logger.error(f"Error de BD durante login: {e}", exc_info=True)
            flash('Error de conexión al servidor. Intente más tarde.', 'danger')
            return render_template('auth/login.html'), 500

        if usuario is None:
            _registrar_fallo(username)
            flash('Usuario o contraseña incorrectos.', 'danger')
            return render_template('auth/login.html'), 401

        # --- ÉXITO: Crear sesión nueva (evita reutilizar una sesión anterior) ---
        _intentos_fallidos.pop(_clave_intentos(username), None)
        next_url = session.get('next_url')
        session.clear()
        session.permanent = True
        session['usuario'] = usuario.to_dict()

        flash(f'Bienvenido, {usuario.nombre_completo}!', 'success')
        logger.info(
            f"Sesión iniciada: '{username}' | Rol: {usuario.nombre_rol} "
            f"| IP: {request.remote_addr}"
        )

        # Redirigir a la URL original si la hay (guardada por @login_required)
        if not _url_interna(next_url):
            next_url = None
        return redirect(next_url or url_for('dashboard.index'))

    # GET: mostrar formulario vacío
    return render_template('auth/login.html')


# ---------------------------------------------------------------------------
# RUTA: Logout
# ---------------------------------------------------------------------------

@auth_bp.route('/logout', methods=['POST'])
def logout():
    """
    Cierra la sesión del usuario limpiando todos los datos de sesión.
    Solo acepta POST (con token CSRF) para que ningún enlace externo
    pueda cerrar la sesión del usuario sin que él lo pida.
    """
    nombre = session.get('usuario', {}).get('nombre_completo', 'Usuario')
    session.clear()

    flash(f'Sesión de {nombre} cerrada exitosamente.', 'info')
    logger.info(f"Sesión cerrada para: '{nombre}'")
    return redirect(url_for('auth.login'))
