# =============================================================================
# app/utils/decorators.py - Decoradores de Seguridad
#
# PRINCIPIO S (SRP): Solo contiene decoradores de control de acceso.
#   - login_required: Verifica que haya una sesión activa.
#   - role_required:  Verifica el rol del usuario en sesión.
#
# USO EN RUTAS:
#   @dashboard_bp.route('/dashboard')
#   @login_required
#   def index(): ...
#
#   @ventas_bp.route('/nueva')
#   @login_required
#   @role_required('Admin', 'Vendedor')
#   def nueva_venta(): ...
# =============================================================================

import logging
from functools import wraps
from flask import session, redirect, url_for, flash, request, abort

from app.models.usuario import Usuario

logger = logging.getLogger(__name__)

# Nombres de roles (deben coincidir con la tabla Rol)
ROL_ADMIN = 'Admin'
ROL_VENDEDOR = 'Vendedor'
ROL_BODEGUERO = 'Bodeguero'
ROL_CHOFER = 'Chofer'


def login_required(f):
    """
    Decorador que protege una ruta verificando que haya una sesión activa.

    Si no hay sesión:
      - Guarda la URL original en la sesión para redirigir después del login.
      - Muestra mensaje de error.
      - Redirige a /auth/login.

    Si hay sesión:
      - Inyecta el objeto `current_user` (Usuario) en los kwargs de la vista
        para que la ruta pueda usarlo sin repetir la lógica de sesión.
    """
    @wraps(f)
    def decorated_function(*args, **kwargs):
        usuario_data = session.get('usuario')

        if not usuario_data:
            # Guardar URL de destino para redirigir tras el login
            session['next_url'] = request.url
            flash('Debe iniciar sesión para acceder a esta sección.', 'warning')
            logger.warning(f"Acceso denegado (sin sesión) a: {request.url}")
            return redirect(url_for('auth.login'))

        # Verificar que la sesión tiene los datos mínimos requeridos
        if not all(k in usuario_data for k in ('id_usuario', 'nombre_usuario', 'id_rol')):
            session.clear()
            flash('Sesión inválida. Por favor inicie sesión nuevamente.', 'danger')
            return redirect(url_for('auth.login'))

        return f(*args, **kwargs)

    return decorated_function


def role_required(*roles_permitidos: str):
    """
    Decorador factory que restringe el acceso a rutas según el rol del usuario.

    Uso:
        @role_required('Admin')                  # Solo admins
        @role_required('Admin', 'Vendedor')      # Admin O Vendedor

    El decorador DEBE usarse DESPUÉS de @login_required para garantizar
    que la sesión ya fue verificada.

    Args:
        *roles_permitidos: Lista de nombres de roles con acceso permitido.
    """
    def decorator(f):
        @wraps(f)
        def decorated_function(*args, **kwargs):
            usuario_data = session.get('usuario', {})
            rol_actual = usuario_data.get('nombre_rol', '').lower()
            roles_normalizados = [r.lower() for r in roles_permitidos]

            if rol_actual not in roles_normalizados:
                logger.warning(
                    f"Acceso denegado: usuario '{usuario_data.get('nombre_usuario')}' "
                    f"con rol '{rol_actual}' intentó acceder a ruta restringida para {roles_permitidos}."
                )
                flash(
                    f'Acceso denegado. Esta función requiere rol: {", ".join(roles_permitidos)}.',
                    'danger'
                )
                abort(403)

            return f(*args, **kwargs)

        return decorated_function
    return decorator


def tiene_rol(*roles: str) -> bool:
    """
    Indica si el usuario en sesión tiene alguno de los roles indicados.
    Se usa en las plantillas para mostrar u ocultar opciones del menú.
    """
    rol_actual = session.get('usuario', {}).get('nombre_rol', '').lower()
    return rol_actual in [r.lower() for r in roles]


def get_current_user() -> dict:
    """
    Función helper para obtener los datos del usuario logueado desde la sesión.
    Retorna un dict vacío si no hay sesión activa.
    Usar en templates vía context_processor o en rutas directamente.
    """
    return session.get('usuario', {})
