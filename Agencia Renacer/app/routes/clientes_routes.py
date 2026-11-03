# =============================================================================
# app/routes/clientes_routes.py - Blueprint de Gestión de Clientes
#
# PRINCIPIO S (SRP): Recibe peticiones HTTP de clientes, delega al servicio y responde.
# PRINCIPIO D (DIP): Inyecta el cursor al ClienteService.
# =============================================================================

import logging
from flask import Blueprint, render_template, request, redirect, url_for, jsonify, flash, session

from app.utils.db_connection import get_db_cursor
from app.utils.decorators import (
    login_required, role_required,
    ROL_ADMIN, ROL_VENDEDOR, ROL_BODEGUERO, ROL_CHOFER,
)
from app.services.cliente_service import ClienteService

logger = logging.getLogger(__name__)

clientes_bp = Blueprint('clientes', __name__)


# -----------------------------------------------------------------------------
# LISTADO DE CLIENTES
# -----------------------------------------------------------------------------

@clientes_bp.route('/')
@login_required
@role_required(ROL_ADMIN, ROL_VENDEDOR)
def index():
    """Lista todos los clientes con sus respectivos saldos de dinero y envases."""
    with get_db_cursor() as (conn, cursor):
        servicio = ClienteService(cursor)
        clientes = servicio.listar_clientes(solo_activos=True)

    return render_template(
        'clientes/index.html',
        clientes=clientes,
        titulo='Cartera de Clientes'
    )


# -----------------------------------------------------------------------------
# DETALLE DEL CLIENTE
# -----------------------------------------------------------------------------

@clientes_bp.route('/ver/<int:id_cliente>')
@login_required
@role_required(ROL_ADMIN, ROL_VENDEDOR)
def ver(id_cliente: int):
    """Muestra la ficha detallada del cliente y su historial de movimientos."""
    try:
        with get_db_cursor() as (conn, cursor):
            servicio = ClienteService(cursor)
            detalle = servicio.obtener_detalle_completo(id_cliente)

        return render_template(
            'clientes/ver.html',
            cliente=detalle['cliente'],
            historial=detalle['historial'],
            pagos=detalle['pagos'],
            titulo=f"Ficha de Cliente - {detalle['cliente']['nombre_comercial']}"
        )
    except ValueError as e:
        flash(str(e), 'warning')
        return redirect(url_for('clientes.index'))
    except Exception as e:
        logger.error(f"Error al consultar detalle cliente #{id_cliente}: {e}", exc_info=True)
        flash('Error interno al consultar el cliente.', 'danger')
        return redirect(url_for('clientes.index'))


# -----------------------------------------------------------------------------
# NUEVO CLIENTE
# -----------------------------------------------------------------------------

@clientes_bp.route('/nuevo', methods=['GET', 'POST'])
@login_required
@role_required(ROL_ADMIN, ROL_VENDEDOR)
def nuevo():
    """Muestra el formulario y procesa el registro de un nuevo cliente."""
    if request.method == 'POST':
        datos = {
            'nombre_comercial': request.form.get('nombre_comercial', ''),
            'nombre_contacto': request.form.get('nombre_contacto', ''),
            'ruc_cedula': request.form.get('ruc_cedula', ''),
            'telefono': request.form.get('telefono', ''),
            'direccion': request.form.get('direccion', ''),
            'limite_credito_dinero': request.form.get('limite_credito_dinero', 0),
            'limite_credito_envases': request.form.get('limite_credito_envases', 0),
            'saldo_dinero': request.form.get('saldo_dinero', 0),
            'saldo_envases': request.form.get('saldo_envases', 0),
        }

        try:
            with get_db_cursor(commit=True) as (conn, cursor):
                servicio = ClienteService(cursor)
                nuevo_id = servicio.registrar_cliente(datos)

            flash(f"Cliente '{datos['nombre_comercial']}' registrado con éxito.", 'success')
            return redirect(url_for('clientes.index'))

        except ValueError as e:
            flash(str(e), 'warning')
        except Exception as e:
            logger.error(f"Error al registrar cliente: {e}", exc_info=True)
            flash('Error interno al registrar el cliente.', 'danger')

    return render_template(
        'clientes/formulario.html',
        cliente=None,
        modo='nuevo',
        titulo='Nuevo Cliente'
    )


# -----------------------------------------------------------------------------
# EDITAR CLIENTE
# -----------------------------------------------------------------------------

@clientes_bp.route('/editar/<int:id_cliente>', methods=['GET', 'POST'])
@login_required
@role_required(ROL_ADMIN, ROL_VENDEDOR)
def editar(id_cliente: int):
    """Muestra el formulario y procesa la actualización de datos del cliente."""
    if request.method == 'POST':
        datos = {
            'nombre_comercial': request.form.get('nombre_comercial', ''),
            'nombre_contacto': request.form.get('nombre_contacto', ''),
            'ruc_cedula': request.form.get('ruc_cedula', ''),
            'telefono': request.form.get('telefono', ''),
            'direccion': request.form.get('direccion', ''),
            'limite_credito_dinero': request.form.get('limite_credito_dinero', 0),
            'limite_credito_envases': request.form.get('limite_credito_envases', 0),
            'estado': 1 if request.form.get('estado') in ('1', 'on', 'true') else 0
        }

        try:
            with get_db_cursor(commit=True) as (conn, cursor):
                servicio = ClienteService(cursor)
                servicio.modificar_cliente(id_cliente, datos)

            flash(f"Cliente '{datos['nombre_comercial']}' actualizado exitosamente.", 'success')
            return redirect(url_for('clientes.index'))

        except ValueError as e:
            flash(str(e), 'warning')
        except Exception as e:
            logger.error(f"Error al actualizar cliente #{id_cliente}: {e}", exc_info=True)
            flash('Error interno al actualizar el cliente.', 'danger')

    with get_db_cursor() as (conn, cursor):
        servicio = ClienteService(cursor)
        cliente = servicio.obtener_cliente(id_cliente)

    if not cliente:
        flash(f"El cliente #{id_cliente} no fue encontrado.", 'danger')
        return redirect(url_for('clientes.index'))

    return render_template(
        'clientes/formulario.html',
        cliente=cliente,
        modo='editar',
        titulo=f"Editar Cliente - {cliente['nombre_comercial']}"
    )


# -----------------------------------------------------------------------------
# ELIMINAR CLIENTE
# -----------------------------------------------------------------------------

@clientes_bp.route('/eliminar/<int:id_cliente>', methods=['POST'])
@login_required
@role_required(ROL_ADMIN)
def eliminar(id_cliente: int):
    """Realiza la desactivación del cliente verificando que no tenga saldos pendientes."""
    try:
        with get_db_cursor(commit=True) as (conn, cursor):
            servicio = ClienteService(cursor)
            servicio.eliminar_cliente(id_cliente)

        flash('Cliente desactivado del catálogo.', 'info')
    except ValueError as e:
        flash(str(e), 'warning')
    except Exception as e:
        logger.error(f"Error al desactivar cliente #{id_cliente}: {e}", exc_info=True)
        flash('Error al desactivar el cliente.', 'danger')

    return redirect(url_for('clientes.index'))


# -----------------------------------------------------------------------------
# REGISTRAR ABONO (PAGO DE DEUDA)
# -----------------------------------------------------------------------------

@clientes_bp.route('/<int:id_cliente>/abono', methods=['POST'])
@login_required
@role_required(ROL_ADMIN, ROL_VENDEDOR)
def abono(id_cliente: int):
    """Registra un pago del cliente y descuenta su deuda."""
    try:
        with get_db_cursor(commit=True) as (conn, cursor):
            servicio = ClienteService(cursor)
            res = servicio.registrar_abono(
                id_cliente=id_cliente,
                id_usuario=session['usuario']['id_usuario'],
                monto=request.form.get('monto', ''),
                metodo_pago=request.form.get('metodo_pago', 'Efectivo'),
                observacion=request.form.get('observacion', ''),
            )
        flash(
            f"Abono de C$ {res['monto']:,.2f} registrado. "
            f"Deuda restante: C$ {res['saldo_restante']:,.2f}.", 'success'
        )
    except ValueError as e:
        flash(str(e), 'warning')
    except Exception as e:
        logger.error(f"Error al registrar abono cliente #{id_cliente}: {e}", exc_info=True)
        flash('Error interno al registrar el abono.', 'danger')

    return redirect(url_for('clientes.ver', id_cliente=id_cliente))


# -----------------------------------------------------------------------------
# API JSON (CONSULTA AJAX DE SALDO)
# -----------------------------------------------------------------------------

@clientes_bp.route('/api/saldo/<int:id_cliente>', methods=['GET'])
@login_required
@role_required(ROL_ADMIN, ROL_VENDEDOR)
def api_saldo(id_cliente: int):
    """Retorna los saldos de dinero y envases del cliente en formato JSON."""
    try:
        with get_db_cursor() as (conn, cursor):
            servicio = ClienteService(cursor)
            info = servicio.obtener_saldo_cliente(id_cliente)
        return jsonify({'ok': True, 'data': info})
    except ValueError as e:
        return jsonify({'ok': False, 'error': str(e)}), 404
    except Exception as e:
        logger.error(f"Error en API saldo cliente #{id_cliente}: {e}")
        return jsonify({'ok': False, 'error': 'Error interno de servidor'}), 500
