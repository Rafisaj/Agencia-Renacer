# =============================================================================
# app/routes/perfil_routes.py - Blueprint de Perfil del Usuario Logueado
#
# PRINCIPIO S (SRP): Solo recibe peticiones HTTP y delega a PerfilService.
#   - NO contiene lógica de hashing ni validaciones de negocio.
#   - NO ejecuta SQL directamente.
#
# SEGURIDAD:
#   - Todas las rutas requieren @login_required.
#   - El usuario SOLO puede editar su propio perfil (id_usuario desde sesión).
#   - NO permite cambiar rol ni estado desde aquí.
#
# FLUJO (DIP):
#   Ruta → extrae datos de form/sesión
#         → abre get_db_cursor()
#         → instancia PerfilService(cursor)
#         → llama al método del servicio
#         → flash + redirect
# =============================================================================

import logging
from flask import (
    Blueprint, render_template, request, redirect,
    url_for, flash, session
)

from app.utils.db_connection import get_db_cursor
from app.utils.decorators import login_required
from app.services.perfil_service import PerfilService

logger = logging.getLogger(__name__)

perfil_bp = Blueprint('perfil', __name__)


# ---------------------------------------------------------------------------
# RUTA: Ver Perfil
# ---------------------------------------------------------------------------

@perfil_bp.route('/')
@login_required
def index():
    """
    GET /perfil/
    Muestra el perfil completo del usuario logueado.
    Obtiene id_usuario desde flask.session (nunca desde la URL).
    """
    id_usuario = session['usuario']['id_usuario']

    try:
        with get_db_cursor() as (conn, cursor):
            servicio = PerfilService(cursor)
            perfil = servicio.obtener_perfil(id_usuario)

    except ValueError as e:
        flash(str(e), 'danger')
        return redirect(url_for('dashboard.index'))
    except Exception as e:
        logger.error(f"Error al cargar perfil de usuario #{id_usuario}: {e}", exc_info=True)
        flash('Error al cargar el perfil. Intente nuevamente.', 'danger')
        return redirect(url_for('dashboard.index'))

    return render_template(
        'perfil/index.html',
        perfil=perfil,
        titulo='Mi Perfil',
    )


# ---------------------------------------------------------------------------
# RUTA: Actualizar Datos Básicos del Perfil
# ---------------------------------------------------------------------------

@perfil_bp.route('/actualizar', methods=['POST'])
@login_required
def actualizar():
    """
    POST /perfil/actualizar
    Procesa la actualización de nombre completo y nombre de usuario.
    Seguridad: id_usuario siempre viene de la sesión, nunca del form.
    """
    id_usuario = session['usuario']['id_usuario']
    nombre_completo = request.form.get('nombre_completo', '').strip()
    nombre_usuario  = request.form.get('nombre_usuario', '').strip()

    try:
        with get_db_cursor(commit=True) as (conn, cursor):
            servicio = PerfilService(cursor)
            servicio.actualizar_perfil(id_usuario, nombre_completo, nombre_usuario)

        # Actualizar los datos de la sesión para que el navbar refleje el cambio
        session['usuario']['nombre_completo'] = nombre_completo
        session['usuario']['nombre_usuario']  = nombre_usuario
        session.modified = True  # Forzar re-serialización de la sesión Flask

        flash('Perfil actualizado correctamente.', 'success')
        logger.info(f"Perfil actualizado: usuario ID {id_usuario} → '{nombre_usuario}'.")

    except ValueError as e:
        flash(str(e), 'warning')
    except Exception as e:
        logger.error(f"Error al actualizar perfil #{id_usuario}: {e}", exc_info=True)
        flash('Error interno al actualizar el perfil.', 'danger')

    return redirect(url_for('perfil.index'))


# ---------------------------------------------------------------------------
# RUTA: Cambiar Contraseña
# ---------------------------------------------------------------------------

@perfil_bp.route('/cambiar-password', methods=['POST'])
@login_required
def cambiar_password():
    """
    POST /perfil/cambiar-password
    Cambia la contraseña del usuario logueado.
    Requiere contraseña actual correcta para proceder.
    Seguridad: id_usuario siempre viene de la sesión.
    """
    id_usuario        = session['usuario']['id_usuario']
    password_actual   = request.form.get('password_actual', '')
    nueva_password    = request.form.get('nueva_password', '')
    confirmar         = request.form.get('confirmar_password', '')

    try:
        with get_db_cursor(commit=True) as (conn, cursor):
            servicio = PerfilService(cursor)
            servicio.cambiar_password(
                id_usuario=id_usuario,
                password_actual=password_actual,
                nueva_password=nueva_password,
                confirmar_password=confirmar,
            )

        flash('Contraseña cambiada exitosamente.', 'success')
        logger.info(f"Contraseña cambiada para usuario ID {id_usuario}.")

    except PermissionError as e:
        # Contraseña actual incorrecta — mostrar error claro
        flash('La contraseña actual es incorrecta.', 'danger')
        logger.warning(f"Intento de cambio de contraseña fallido para usuario ID {id_usuario}.")
    except ValueError as e:
        flash(str(e), 'warning')
    except Exception as e:
        logger.error(f"Error al cambiar contraseña usuario #{id_usuario}: {e}", exc_info=True)
        flash('Error interno al cambiar la contraseña.', 'danger')

    return redirect(url_for('perfil.index'))


# ---------------------------------------------------------------------------
# RUTA: Acceso a Configuración (solo Admin)
# ---------------------------------------------------------------------------

@perfil_bp.route('/configuracion')
@login_required
def configuracion():
    """
    GET /perfil/configuracion
    Redirige al panel de configuración de empresa si el usuario es Admin.
    Si no es Admin, muestra flash de acceso denegado y redirige al perfil.
    """
    rol_actual = session.get('usuario', {}).get('nombre_rol', '').lower()

    if rol_actual != 'admin':
        flash(
            'Acceso denegado. La configuración del sistema solo está disponible para administradores.',
            'danger'
        )
        logger.warning(
            f"Acceso denegado a configuración: usuario ID "
            f"{session['usuario'].get('id_usuario')} con rol '{rol_actual}'."
        )
        return redirect(url_for('perfil.index'))

    return redirect(url_for('admin.configuracion_index'))
