# =============================================================================
# app/routes/ventas_routes.py - Blueprint de Ventas y Movimientos Transaccionales
#
# PRINCIPIO S (SRP): Recibe peticiones HTTP, valida estructura, delega al servicio
#                    y responde. Cero SQL y cero cálculo de saldos en la ruta.
# PRINCIPIO D (DIP): Inyecta el cursor a VentaService con context manager transaccional.
# =============================================================================

import logging
from flask import (
    Blueprint, render_template, request, redirect,
    url_for, jsonify, flash, session, abort
)
from werkzeug.exceptions import HTTPException

from app.utils.db_connection import get_db_cursor
from app.utils.decorators import (
    login_required, role_required, tiene_rol,
    ROL_ADMIN, ROL_VENDEDOR, ROL_BODEGUERO, ROL_CHOFER,
)
from app.services.venta_service import VentaService, LineaVenta
from app.services.inventario_service import InventarioService
from app.services.cliente_service import ClienteService

logger = logging.getLogger(__name__)

ventas_bp = Blueprint('ventas', __name__)


def _verificar_acceso_movimiento(movimiento: dict) -> None:
    """Un Chofer solo puede consultar los movimientos que él mismo registró."""
    if tiene_rol(ROL_CHOFER) and movimiento.get('id_usuario') != session['usuario']['id_usuario']:
        abort(403)


# -----------------------------------------------------------------------------
# FORMULARIO NUEVA VENTA (GET)
# -----------------------------------------------------------------------------

@ventas_bp.route('/nueva', methods=['GET'])
@login_required
@role_required(ROL_ADMIN, ROL_VENDEDOR)
def nueva_venta():
    """
    Carga el formulario interactivo multi-paso para registrar una venta o recolección.
    """
    with get_db_cursor() as (conn, cursor):
        cli_svc = ClienteService(cursor)
        inv_svc = InventarioService(cursor)
        vta_svc = VentaService(cursor)

        clientes = cli_svc.listar_clientes(solo_activos=True)
        productos = inv_svc.listar_productos(solo_activos=True)
        vehiculos = vta_svc.obtener_vehiculos_disponibles()

    return render_template(
        'ventas/nueva.html',
        clientes=clientes,
        productos=productos,
        vehiculos=vehiculos,
        titulo='Nueva Venta / Recolección'
    )


# -----------------------------------------------------------------------------
# PROCESAR VENTA (POST) - TRANSACCIÓN ATÓMICA
# -----------------------------------------------------------------------------

@ventas_bp.route('/procesar', methods=['POST'])
@login_required
@role_required(ROL_ADMIN, ROL_VENDEDOR)
def procesar():
    """
    Recibe los datos del pedido (Form-Data o JSON), construye los DTOs
    y orquesta la transacción atómica a través de VentaService.
    """
    is_json = request.is_json
    data = request.get_json() if is_json else request.form

    try:
        id_cliente = int(data.get('id_cliente'))
        id_vehiculo_raw = data.get('id_vehiculo')
        id_vehiculo = int(id_vehiculo_raw) if id_vehiculo_raw and str(id_vehiculo_raw).isdigit() else None
        metodo_pago = str(data.get('metodo_pago', 'Efectivo')).strip()
        observacion = str(data.get('observacion', '')).strip() or None
        # El usuario SIEMPRE sale de la sesión (login_required garantiza que existe)
        id_usuario = session['usuario']['id_usuario']

        # Extracción de líneas
        lineas: list[LineaVenta] = []

        if is_json:
            items = data.get('items', [])
            for item in items:
                lineas.append(LineaVenta(
                    id_producto=int(item['id_producto']),
                    cantidad=int(item['cantidad']),
                    tipo_operacion=str(item.get('tipo_operacion', 'ENTREGA')).upper(),
                    precio_unitario=float(item.get('precio_unitario', 0.0))
                ))
        else:
            # Viene de formulario multipart / standard POST con arrays paralelos
            prod_ids = request.form.getlist('id_producto[]')
            cantidades = request.form.getlist('cantidad[]')
            precios = request.form.getlist('precio_unitario[]')
            tipos_op = request.form.getlist('tipo_operacion[]')

            for pid, cant, prec, top in zip(prod_ids, cantidades, precios, tipos_op):
                if pid and cant:
                    lineas.append(LineaVenta(
                        id_producto=int(pid),
                        cantidad=int(cant),
                        tipo_operacion=str(top).upper(),
                        precio_unitario=float(prec or 0.0)
                    ))

        if not lineas:
            raise ValueError("Debe agregar al menos una línea de producto a la venta.")

    except (ValueError, TypeError) as e:
        logger.warning(f"Error de parseo en formulario de venta: {e}")
        if is_json:
            return jsonify({'ok': False, 'error': f"Datos de entrada inválidos: {e}"}), 400
        flash(f"Datos de venta inválidos: {e}", 'danger')
        return redirect(url_for('ventas.nueva_venta'))

    # --- INYECCIÓN TRANSACCIONAL ---
    try:
        with get_db_cursor(commit=True) as (conn, cursor):
            servicio = VentaService(cursor)
            resultado = servicio.procesar_venta(
                id_cliente=id_cliente,
                id_usuario=id_usuario,
                id_vehiculo=id_vehiculo,
                lineas=lineas,
                metodo_pago=metodo_pago,
                observacion=observacion
            )

        if resultado.numero_factura:
            msg_exito = (f"Venta procesada exitosamente. Factura #{resultado.numero_factura} "
                         f"(Total: C$ {resultado.total:,.2f}).")
        else:
            msg_exito = (f"Recolección registrada: {resultado.envases_recolectados} envases "
                         f"devueltos (sin cargo).")
        if is_json:
            return jsonify({
                'ok': True,
                'mensaje': msg_exito,
                'id_movimiento': resultado.id_movimiento,
                'factura_id': resultado.factura_id,
                'numero_factura': resultado.numero_factura,
                'total': resultado.total,
                'redirect_url': url_for('ventas.ver', id_movimiento=resultado.id_movimiento)
            })

        flash(msg_exito, 'success')
        return redirect(url_for('ventas.ver', id_movimiento=resultado.id_movimiento))

    except ValueError as e:
        logger.warning(f"Regla de negocio no satisfecha en venta: {e}")
        if is_json:
            return jsonify({'ok': False, 'error': str(e)}), 422
        flash(str(e), 'warning')
        return redirect(url_for('ventas.nueva_venta'))

    except Exception as e:
        logger.error(f"Falla inesperada al procesar venta: {e}", exc_info=True)
        if is_json:
            return jsonify({'ok': False, 'error': 'Error interno de base de datos. Transacción revertida.'}), 500
        flash('Error interno al procesar la venta. La transacción fue revertida.', 'danger')
        return redirect(url_for('ventas.nueva_venta'))


# -----------------------------------------------------------------------------
# HISTORIAL DE VENTAS (GET)
# -----------------------------------------------------------------------------

@ventas_bp.route('/')
@ventas_bp.route('/historial')
@login_required
@role_required(ROL_ADMIN, ROL_VENDEDOR)
def index():
    """Muestra el historial completo de ventas y recolecciones registradas."""
    with get_db_cursor() as (conn, cursor):
        servicio = VentaService(cursor)
        movimientos = servicio.listar_historial_ventas()

    return render_template(
        'ventas/index.html',
        movimientos=movimientos,
        titulo='Historial de Ventas y Movimientos'
    )


# -----------------------------------------------------------------------------
# DETALLE DEL MOVIMIENTO (GET)
# -----------------------------------------------------------------------------

@ventas_bp.route('/ver/<int:id_movimiento>')
@login_required
@role_required(ROL_ADMIN, ROL_VENDEDOR, ROL_CHOFER)
def ver(id_movimiento: int):
    """Muestra la ficha detallada del movimiento y sus líneas de producto."""
    try:
        with get_db_cursor() as (conn, cursor):
            servicio = VentaService(cursor)
            info = servicio.obtener_detalle_venta(id_movimiento)
        _verificar_acceso_movimiento(info['movimiento'])

        return render_template(
            'ventas/ver.html',
            movimiento=info['movimiento'],
            detalles=info['detalles'],
            titulo=f"Detalle de Movimiento #{id_movimiento}"
        )
    except ValueError as e:
        flash(str(e), 'warning')
        return redirect(url_for('ventas.index'))
    except HTTPException:
        raise  # 403 del control de acceso
    except Exception as e:
        logger.error(f"Error al consultar movimiento #{id_movimiento}: {e}", exc_info=True)
        flash('Error al consultar el movimiento.', 'danger')
        return redirect(url_for('ventas.index'))


# -----------------------------------------------------------------------------
# FACTURA FISCAL DGI (GET)
# -----------------------------------------------------------------------------

@ventas_bp.route('/factura/<int:id_movimiento>')
@login_required
@role_required(ROL_ADMIN, ROL_VENDEDOR, ROL_CHOFER)
def factura(id_movimiento: int):
    """Muestra el comprobante fiscal en formato imprimible con normativa DGI."""
    try:
        with get_db_cursor() as (conn, cursor):
            servicio = VentaService(cursor)
            info = servicio.obtener_detalle_venta(id_movimiento)
        _verificar_acceso_movimiento(info['movimiento'])
        if not info['movimiento'].get('id_factura'):
            flash('Este movimiento es una recolección de envases y no tiene factura.', 'info')
            return redirect(url_for('ventas.ver', id_movimiento=id_movimiento))

        return render_template(
            'ventas/factura.html',
            movimiento=info['movimiento'],
            detalles=info['detalles'],
            titulo=f"Factura #{info['movimiento']['numero_factura'] or id_movimiento}"
        )
    except ValueError as e:
        flash(str(e), 'warning')
        return redirect(url_for('ventas.index'))


# -----------------------------------------------------------------------------
# APIS JSON (AJAX EN TIEMPO REAL)
# -----------------------------------------------------------------------------

@ventas_bp.route('/api/productos', methods=['GET'])
@login_required
@role_required(ROL_ADMIN, ROL_VENDEDOR)
def api_productos():
    """Retorna productos activos con stock para autocomplete o dropdown dinámico."""
    query = request.args.get('q', '').strip().lower()
    with get_db_cursor() as (conn, cursor):
        inv_svc = InventarioService(cursor)
        prods = inv_svc.listar_productos(solo_activos=True)

    if query:
        prods = [
            p for p in prods
            if query in p['nombre'].lower() or query in p['codigo'].lower()
        ]

    return jsonify({'ok': True, 'data': prods})


@ventas_bp.route('/api/clientes/<int:id_cliente>', methods=['GET'])
@login_required
@role_required(ROL_ADMIN, ROL_VENDEDOR, ROL_CHOFER)
def api_cliente_saldo(id_cliente: int):
    """Retorna el estado de saldo y crédito del cliente en tiempo real."""
    try:
        with get_db_cursor() as (conn, cursor):
            cli_svc = ClienteService(cursor)
            info = cli_svc.obtener_saldo_cliente(id_cliente)
        return jsonify({'ok': True, 'data': info})
    except ValueError as e:
        return jsonify({'ok': False, 'error': str(e)}), 404
    except Exception as e:
        logger.error(f"Error en API cliente #{id_cliente}: {e}")
        return jsonify({'ok': False, 'error': 'Error interno'}), 500
