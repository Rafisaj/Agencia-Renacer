# =============================================================================
# app/routes/admin_routes.py - Blueprint de Administración del Sistema
#
# PRINCIPIO S (SRP): Solo recibe peticiones HTTP, valida estructura básica
#   y delega TODO a AdminService. Sin SQL ni lógica de negocio.
# PRINCIPIO D (DIP): Inyecta el cursor a AdminService.
#
# SEGURIDAD: Todas las rutas requieren @login_required + @role_required('Admin')
# =============================================================================

import logging
import os
from flask import (
    Blueprint, render_template, request, redirect,
    url_for, flash, session, current_app
)

from app.utils.db_connection import get_db_cursor
from app.utils.decorators import login_required, role_required
from app.services.admin_service import AdminService

logger = logging.getLogger(__name__)

admin_bp = Blueprint('admin', __name__)


# =============================================================================
# GESTIÓN DE USUARIOS
# =============================================================================

@admin_bp.route('/usuarios')
@login_required
@role_required('Admin')
def usuarios_index():
    """Lista todos los usuarios del sistema con su rol y estado."""
    with get_db_cursor() as (conn, cursor):
        servicio = AdminService(cursor)
        usuarios = servicio.listar_usuarios()

    return render_template(
        'admin/usuarios/index.html',
        usuarios=usuarios,
        titulo='Gestión de Usuarios'
    )


@admin_bp.route('/usuarios/nuevo', methods=['GET', 'POST'])
@login_required
@role_required('Admin')
def usuario_nuevo():
    """Muestra el formulario y procesa la creación de un nuevo usuario."""
    if request.method == 'POST':
        try:
            with get_db_cursor(commit=True) as (conn, cursor):
                servicio = AdminService(cursor)
                nuevo_id = servicio.crear_usuario(
                    nombre_usuario=request.form.get('nombre_usuario', ''),
                    nombre_completo=request.form.get('nombre_completo', ''),
                    password=request.form.get('password', ''),
                    id_rol=request.form.get('id_rol', 0),
                )

            flash(
                f"Usuario '{request.form.get('nombre_usuario')}' creado exitosamente.",
                'success'
            )
            return redirect(url_for('admin.usuarios_index'))

        except ValueError as e:
            flash(str(e), 'warning')
        except Exception as e:
            logger.error(f"Error al crear usuario: {e}", exc_info=True)
            flash('Error interno al crear el usuario.', 'danger')

    # GET o error en POST: mostrar formulario con roles
    with get_db_cursor() as (conn, cursor):
        servicio = AdminService(cursor)
        roles = servicio.obtener_roles()

    return render_template(
        'admin/usuarios/formulario.html',
        usuario=None,
        roles=roles,
        modo='nuevo',
        titulo='Nuevo Usuario'
    )


@admin_bp.route('/usuarios/editar/<int:id_usuario>', methods=['GET', 'POST'])
@login_required
@role_required('Admin')
def usuario_editar(id_usuario: int):
    """Muestra el formulario y procesa la actualización de un usuario."""
    id_sesion = session.get('usuario', {}).get('id_usuario', 0)

    if request.method == 'POST':
        try:
            estado = 1 if request.form.get('estado') in ('1', 'on', 'true') else 0

            with get_db_cursor(commit=True) as (conn, cursor):
                servicio = AdminService(cursor)
                servicio.modificar_usuario(
                    id_usuario=id_usuario,
                    nombre_completo=request.form.get('nombre_completo', ''),
                    id_rol=int(request.form.get('id_rol', 0)),
                    estado=estado,
                    id_usuario_sesion=id_sesion,
                )

            flash('Usuario actualizado exitosamente.', 'success')
            return redirect(url_for('admin.usuarios_index'))

        except ValueError as e:
            flash(str(e), 'warning')
        except Exception as e:
            logger.error(f"Error al actualizar usuario #{id_usuario}: {e}", exc_info=True)
            flash('Error interno al actualizar el usuario.', 'danger')

    # GET o re-render por error
    try:
        with get_db_cursor() as (conn, cursor):
            servicio = AdminService(cursor)
            usuario = servicio.obtener_usuario(id_usuario)
            roles = servicio.obtener_roles()
    except ValueError as e:
        flash(str(e), 'warning')
        return redirect(url_for('admin.usuarios_index'))

    return render_template(
        'admin/usuarios/formulario.html',
        usuario=usuario,
        roles=roles,
        modo='editar',
        titulo=f"Editar Usuario — {usuario['nombre_completo']}",
        id_usuario_sesion=id_sesion,
    )


@admin_bp.route('/usuarios/cambiar-password/<int:id_usuario>', methods=['POST'])
@login_required
@role_required('Admin')
def usuario_cambiar_password(id_usuario: int):
    """Procesa el cambio de contraseña de un usuario desde el modal."""
    nueva_password = request.form.get('nueva_password', '')
    confirmar = request.form.get('confirmar_password', '')

    if nueva_password != confirmar:
        flash('Las contraseñas no coinciden. Por favor verifique.', 'warning')
        return redirect(url_for('admin.usuarios_index'))

    try:
        with get_db_cursor(commit=True) as (conn, cursor):
            servicio = AdminService(cursor)
            servicio.cambiar_password(id_usuario, nueva_password)

        flash('Contraseña actualizada exitosamente.', 'success')

    except ValueError as e:
        flash(str(e), 'warning')
    except Exception as e:
        logger.error(f"Error al cambiar password usuario #{id_usuario}: {e}", exc_info=True)
        flash('Error interno al cambiar la contraseña.', 'danger')

    return redirect(url_for('admin.usuarios_index'))


@admin_bp.route('/usuarios/desactivar/<int:id_usuario>', methods=['POST'])
@login_required
@role_required('Admin')
def usuario_desactivar(id_usuario: int):
    """Realiza la desactivación lógica de un usuario con validaciones de seguridad."""
    id_sesion = session.get('usuario', {}).get('id_usuario', 0)

    try:
        with get_db_cursor(commit=True) as (conn, cursor):
            servicio = AdminService(cursor)
            servicio.desactivar_usuario(id_usuario, id_sesion)

        flash('Usuario desactivado del sistema.', 'info')

    except ValueError as e:
        flash(str(e), 'warning')
    except Exception as e:
        logger.error(f"Error al desactivar usuario #{id_usuario}: {e}", exc_info=True)
        flash('Error interno al desactivar el usuario.', 'danger')

    return redirect(url_for('admin.usuarios_index'))


# =============================================================================
# CONFIGURACIÓN DE EMPRESA
# =============================================================================

@admin_bp.route('/configuracion')
@login_required
@role_required('Admin')
def configuracion_index():
    """Muestra el panel de configuración de la empresa."""
    try:
        with get_db_cursor() as (conn, cursor):
            servicio = AdminService(cursor)
            config = servicio.obtener_configuracion_empresa()

        return render_template(
            'admin/configuracion/index.html',
            config=config,
            titulo='Configuración de la Empresa'
        )
    except RuntimeError as e:
        flash(str(e), 'danger')
        return redirect(url_for('dashboard.index'))


@admin_bp.route('/configuracion/actualizar', methods=['POST'])
@login_required
@role_required('Admin')
def configuracion_actualizar():
    """Procesa la actualización de los datos de configuración de la empresa."""
    datos = {
        'id_config': request.form.get('id_config', 1),
        'razon_social': request.form.get('razon_social', ''),
        'nombre_comercial': request.form.get('nombre_comercial', ''),
        'ruc': request.form.get('ruc', ''),
        'direccion_matriz': request.form.get('direccion_matriz', ''),
        'telefono': request.form.get('telefono', ''),
        'email': request.form.get('email', ''),
        'actividad_economica': request.form.get('actividad_economica', ''),
        'serie_factura': request.form.get('serie_factura', ''),
        'fecha_inicio_actividades': request.form.get('fecha_inicio_actividades') or None,
    }

    try:
        with get_db_cursor(commit=True) as (conn, cursor):
            servicio = AdminService(cursor)
            servicio.actualizar_configuracion(datos)

        flash('Configuración de la empresa actualizada exitosamente.', 'success')

    except ValueError as e:
        flash(str(e), 'warning')
    except Exception as e:
        logger.error(f"Error al actualizar configuración: {e}", exc_info=True)
        flash('Error interno al guardar la configuración.', 'danger')

    return redirect(url_for('admin.configuracion_index'))


@admin_bp.route('/configuracion/subir-logo', methods=['POST'])
@login_required
@role_required('Admin')
def configuracion_subir_logo():
    """Procesa la subida del logo de la empresa."""
    if 'logo' not in request.files:
        flash('No se seleccionó ningún archivo.', 'warning')
        return redirect(url_for('admin.configuracion_index'))

    archivo = request.files['logo']

    if archivo.filename == '':
        flash('No se seleccionó ningún archivo.', 'warning')
        return redirect(url_for('admin.configuracion_index'))

    try:
        upload_folder = current_app.config.get(
            'UPLOAD_FOLDER',
            os.path.join(current_app.root_path, 'static', 'img', 'logos')
        )

        with get_db_cursor(commit=True) as (conn, cursor):
            servicio = AdminService(cursor)
            ruta = servicio.subir_logo(archivo, upload_folder)

        flash(f'Logo actualizado exitosamente.', 'success')

    except ValueError as e:
        flash(str(e), 'warning')
    except Exception as e:
        logger.error(f"Error al subir logo: {e}", exc_info=True)
        flash('Error interno al subir el logo.', 'danger')

    return redirect(url_for('admin.configuracion_index'))


# =============================================================================
# GESTIÓN DE FLOTA DE VEHÍCULOS
# =============================================================================

@admin_bp.route('/vehiculos')
@login_required
@role_required('Admin')
def vehiculos_index():
    """Lista todos los vehículos de la flota con estadísticas operativas."""
    with get_db_cursor() as (conn, cursor):
        servicio = AdminService(cursor)
        vehiculos = servicio.listar_vehiculos()

    kpis = {
        'total': len(vehiculos),
        'disponibles': len([v for v in vehiculos if v['estado'] == 'DISPONIBLE']),
        'en_ruta': len([v for v in vehiculos if v['estado'] == 'EN_RUTA']),
        'mantenimiento': len([v for v in vehiculos if v['estado'] == 'MANTENIMIENTO']),
        'inactivos': len([v for v in vehiculos if v['estado'] == 'INACTIVO']),
        'capacidad_total': sum(v['capacidad_cajas'] for v in vehiculos if v['estado'] != 'INACTIVO'),
    }

    return render_template(
        'admin/vehiculos/index.html',
        vehiculos=vehiculos,
        kpis=kpis,
        titulo='Flota de Vehículos'
    )


@admin_bp.route('/vehiculos/nuevo', methods=['GET', 'POST'])
@login_required
@role_required('Admin')
def vehiculo_nuevo():
    """Formulario y procesamiento para registrar un nuevo vehículo."""
    if request.method == 'POST':
        try:
            with get_db_cursor(commit=True) as (conn, cursor):
                servicio = AdminService(cursor)
                nuevo_id = servicio.crear_vehiculo(
                    placa=request.form.get('placa', ''),
                    marca=request.form.get('marca', ''),
                    modelo=request.form.get('modelo', ''),
                    capacidad_cajas=request.form.get('capacidad_cajas', 0),
                    estado=request.form.get('estado', 'DISPONIBLE')
                )

            flash(
                f"Vehículo con placa '{request.form.get('placa', '').upper()}' registrado exitosamente.",
                'success'
            )
            return redirect(url_for('admin.vehiculos_index'))

        except ValueError as e:
            flash(str(e), 'warning')
        except Exception as e:
            logger.error(f"Error al registrar vehículo: {e}", exc_info=True)
            flash('Error interno al registrar el vehículo.', 'danger')

    return render_template(
        'admin/vehiculos/formulario.html',
        vehiculo=None,
        modo='nuevo',
        titulo='Registrar Nuevo Vehículo'
    )


@admin_bp.route('/vehiculos/editar/<int:id_vehiculo>', methods=['GET', 'POST'])
@login_required
@role_required('Admin')
def vehiculo_editar(id_vehiculo: int):
    """Formulario y procesamiento para actualizar un vehículo existente."""
    if request.method == 'POST':
        try:
            with get_db_cursor(commit=True) as (conn, cursor):
                servicio = AdminService(cursor)
                servicio.actualizar_vehiculo(
                    id_vehiculo=id_vehiculo,
                    placa=request.form.get('placa', ''),
                    marca=request.form.get('marca', ''),
                    modelo=request.form.get('modelo', ''),
                    capacidad_cajas=request.form.get('capacidad_cajas', 0),
                    estado=request.form.get('estado', 'DISPONIBLE')
                )

            flash('Vehículo actualizado exitosamente.', 'success')
            return redirect(url_for('admin.vehiculos_index'))

        except ValueError as e:
            flash(str(e), 'warning')
        except Exception as e:
            logger.error(f"Error al actualizar vehículo #{id_vehiculo}: {e}", exc_info=True)
            flash('Error interno al actualizar el vehículo.', 'danger')

    # GET o error en POST
    try:
        with get_db_cursor() as (conn, cursor):
            servicio = AdminService(cursor)
            vehiculo = servicio.obtener_vehiculo(id_vehiculo)
    except ValueError as e:
        flash(str(e), 'warning')
        return redirect(url_for('admin.vehiculos_index'))

    return render_template(
        'admin/vehiculos/formulario.html',
        vehiculo=vehiculo,
        modo='editar',
        titulo=f"Editar Vehículo — {vehiculo['placa']}"
    )


@admin_bp.route('/vehiculos/cambiar-estado/<int:id_vehiculo>', methods=['POST'])
@login_required
@role_required('Admin')
def vehiculo_cambiar_estado(id_vehiculo: int):
    """Cambia el estado operativo de un vehículo rápidamente."""
    nuevo_estado = request.form.get('estado', '')
    try:
        with get_db_cursor(commit=True) as (conn, cursor):
            servicio = AdminService(cursor)
            servicio.cambiar_estado_vehiculo(id_vehiculo, nuevo_estado)

        flash(f"Estado de vehículo actualizado a '{nuevo_estado}'.", 'success')

    except ValueError as e:
        flash(str(e), 'warning')
    except Exception as e:
        logger.error(f"Error al cambiar estado de vehículo #{id_vehiculo}: {e}", exc_info=True)
        flash('Error interno al cambiar el estado del vehículo.', 'danger')

    return redirect(url_for('admin.vehiculos_index'))


@admin_bp.route('/vehiculos/eliminar/<int:id_vehiculo>', methods=['POST'])
@login_required
@role_required('Admin')
def vehiculo_eliminar(id_vehiculo: int):
    """Elimina o desactiva un vehículo garantizando integridad referencial."""
    try:
        with get_db_cursor(commit=True) as (conn, cursor):
            servicio = AdminService(cursor)
            res = servicio.eliminar_vehiculo(id_vehiculo)

        tipo_flash = 'success' if res['accion'] == 'eliminado' else 'info'
        flash(res['mensaje'], tipo_flash)

    except ValueError as e:
        flash(str(e), 'warning')
    except Exception as e:
        logger.error(f"Error al procesar eliminación de vehículo #{id_vehiculo}: {e}", exc_info=True)
        flash('Error interno al eliminar el vehículo.', 'danger')

    return redirect(url_for('admin.vehiculos_index'))

