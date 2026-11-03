# =============================================================================
# app/routes/chofer_routes.py - Blueprint del Módulo del Chofer (FASE 7)
#
# PRINCIPIO S (SRP): Solo recibe peticiones HTTP, valida estructura y delega.
# PRINCIPIO D (DIP): Inyecta cursor a RutaService con context manager transaccional.
# AISLAMIENTO: Todas las operaciones filtran por session['usuario']['id_usuario'].
# =============================================================================

import logging
from flask import (
    Blueprint, render_template, request, redirect,
    url_for, flash, session, jsonify
)

from app.utils.db_connection import get_db_cursor
from app.utils.decorators import login_required, role_required
from app.services.ruta_service import RutaService, LineaVenta
from app.services.inventario_service import InventarioService
from app.services.cliente_service import ClienteService
from app.services.venta_service import VentaService

logger = logging.getLogger(__name__)

chofer_bp = Blueprint('chofer', __name__)


def _get_chofer_id() -> int:
    """Helper: extrae el id del chofer logueado desde la sesión."""
    return session.get('usuario', {}).get('id_usuario')


# =============================================================================
# GET / — DASHBOARD DEL CHOFER
# =============================================================================

@chofer_bp.route('/')
@login_required
@role_required('Chofer')
def dashboard():
    """Dashboard personalizado: métricas del día, vehículo y estado de ruta."""
    id_chofer = _get_chofer_id()
    try:
        with get_db_cursor() as (conn, cursor):
            svc = RutaService(cursor)
            datos = svc.obtener_datos_dashboard(id_chofer)

        return render_template(
            'chofer/dashboard.html',
            titulo='Mi Dashboard',
            **datos
        )
    except Exception as e:
        logger.error(f"Error en dashboard del chofer #{id_chofer}: {e}", exc_info=True)
        flash('Error al cargar el dashboard.', 'danger')
        return render_template('chofer/dashboard.html', titulo='Mi Dashboard',
                               metricas_hoy={}, vehiculo=None,
                               resumen_semana={}, ruta_activa=None,
                               fecha_hoy='')


# =============================================================================
# GET /ruta — MI RUTA DE HOY
# =============================================================================

@chofer_bp.route('/ruta')
@login_required
@role_required('Chofer')
def mi_ruta():
    """Vista 'Mi Ruta de Hoy': estado de la ruta y entregas registradas."""
    id_chofer = _get_chofer_id()
    try:
        with get_db_cursor() as (conn, cursor):
            svc = RutaService(cursor)
            ruta = svc.obtener_ruta_activa_hoy(id_chofer)
            entregas = []
            if ruta:
                entregas = svc.obtener_entregas_de_ruta(ruta['id_ruta'], id_chofer)

            # Lista de clientes activos para el formulario de nueva entrega
            cli_svc = ClienteService(cursor)
            clientes = cli_svc.listar_clientes(solo_activos=True)

        return render_template(
            'chofer/ruta/index.html',
            titulo='Mi Ruta de Hoy',
            ruta=ruta,
            entregas=entregas,
            clientes=clientes,
        )
    except Exception as e:
        logger.error(f"Error en mi_ruta chofer #{id_chofer}: {e}", exc_info=True)
        flash('Error al cargar la ruta.', 'danger')
        return redirect(url_for('chofer.dashboard'))


# =============================================================================
# POST /ruta/iniciar — INICIAR RUTA
# =============================================================================

@chofer_bp.route('/ruta/iniciar', methods=['POST'])
@login_required
@role_required('Chofer')
def iniciar_ruta():
    """Inicia la ruta diaria del chofer si no hay una activa."""
    id_chofer = _get_chofer_id()
    try:
        id_vehiculo_raw = request.form.get('id_vehiculo', '').strip()
        if not id_vehiculo_raw or not id_vehiculo_raw.isdigit():
            flash('Debes seleccionar un vehículo para iniciar la ruta.', 'warning')
            return redirect(url_for('chofer.dashboard'))

        id_vehiculo = int(id_vehiculo_raw)

        with get_db_cursor(commit=True) as (conn, cursor):
            svc = RutaService(cursor)
            id_ruta = svc.iniciar_ruta(id_chofer, id_vehiculo)

        flash(f'¡Ruta #{id_ruta} iniciada exitosamente! Buen trabajo hoy.', 'success')
        return redirect(url_for('chofer.mi_ruta'))

    except ValueError as e:
        flash(str(e), 'warning')
        return redirect(url_for('chofer.dashboard'))
    except Exception as e:
        logger.error(f"Error al iniciar ruta para chofer #{id_chofer}: {e}", exc_info=True)
        flash('Error interno al iniciar la ruta.', 'danger')
        return redirect(url_for('chofer.dashboard'))


# =============================================================================
# GET /ruta/entrega/nueva — FORMULARIO DE ENTREGA EN CAMPO
# =============================================================================

@chofer_bp.route('/ruta/entrega/nueva', methods=['GET'])
@login_required
@role_required('Chofer')
def nueva_entrega():
    """Carga el formulario táctil Mobile-First para registrar una entrega en campo."""
    id_chofer = _get_chofer_id()
    try:
        with get_db_cursor() as (conn, cursor):
            svc = RutaService(cursor)
            ruta = svc.obtener_ruta_activa_hoy(id_chofer)
            if not ruta:
                flash('Debes iniciar tu ruta antes de registrar entregas.', 'warning')
                return redirect(url_for('chofer.dashboard'))

            cli_svc = ClienteService(cursor)
            inv_svc = InventarioService(cursor)
            vta_svc = VentaService(cursor)

            clientes  = cli_svc.listar_clientes(solo_activos=True)
            productos = inv_svc.listar_productos(solo_activos=True)

        # Preselección de cliente por query param
        id_cliente_pre = request.args.get('id_cliente', '')

        return render_template(
            'chofer/ruta/entrega_nueva.html',
            titulo='Registrar Entrega',
            ruta=ruta,
            clientes=clientes,
            productos=productos,
            id_cliente_pre=id_cliente_pre,
        )
    except Exception as e:
        logger.error(f"Error al cargar form entrega chofer #{id_chofer}: {e}", exc_info=True)
        flash('Error al cargar el formulario.', 'danger')
        return redirect(url_for('chofer.mi_ruta'))


# =============================================================================
# POST /ruta/entrega/nueva — PROCESAR ENTREGA EN CAMPO
# =============================================================================

@chofer_bp.route('/ruta/entrega/nueva', methods=['POST'])
@login_required
@role_required('Chofer')
def procesar_entrega():
    """Procesa la entrega en campo: llama a RutaService → VentaService → Detalle_Ruta."""
    id_chofer = _get_chofer_id()
    try:
        # Parseo del formulario
        id_cliente_raw = request.form.get('id_cliente', '').strip()
        metodo_pago    = request.form.get('metodo_pago', 'Efectivo').strip()
        monto_raw      = request.form.get('monto_cobrado', '0').strip()
        observacion    = request.form.get('observacion', '').strip() or None

        if not id_cliente_raw or not id_cliente_raw.isdigit():
            flash('Debes seleccionar un cliente válido.', 'warning')
            return redirect(url_for('chofer.nueva_entrega'))

        id_cliente    = int(id_cliente_raw)
        monto_cobrado = float(monto_raw) if monto_raw else 0.0

        # Construir líneas de venta desde los arrays del formulario
        prod_ids  = request.form.getlist('id_producto[]')
        cantidades = request.form.getlist('cantidad[]')
        precios   = request.form.getlist('precio_unitario[]')
        tipos_op  = request.form.getlist('tipo_operacion[]')

        lineas: list[LineaVenta] = []
        for pid, cant, prec, top in zip(prod_ids, cantidades, precios, tipos_op):
            if pid and cant and int(cant) > 0:
                tipo = str(top).upper()
                if tipo == 'VENTA':  # valor antiguo del formulario: equivale a ENTREGA
                    tipo = 'ENTREGA'
                lineas.append(LineaVenta(
                    id_producto=int(pid),
                    cantidad=int(cant),
                    tipo_operacion=tipo,
                    precio_unitario=float(prec or 0.0)
                ))

        if not lineas:
            flash('Debes agregar al menos un producto a la entrega.', 'warning')
            return redirect(url_for('chofer.nueva_entrega'))

    except (ValueError, TypeError) as e:
        logger.warning(f"Error de parseo en form entrega chofer #{id_chofer}: {e}")
        flash(f'Datos de entrega inválidos: {e}', 'danger')
        return redirect(url_for('chofer.nueva_entrega'))

    # Procesamiento transaccional
    try:
        with get_db_cursor(commit=True) as (conn, cursor):
            svc = RutaService(cursor)
            # Obtener el id_vehiculo de la ruta activa
            ruta = svc.obtener_ruta_activa_hoy(id_chofer)
            id_vehiculo = ruta['id_vehiculo'] if ruta else None

            resultado = svc.registrar_entrega(
                id_chofer=id_chofer,
                id_cliente=id_cliente,
                id_vehiculo=id_vehiculo,
                lineas=lineas,
                metodo_pago=metodo_pago,
                monto_cobrado=monto_cobrado,
                observacion=observacion
            )

        if resultado.numero_factura:
            flash(
                f'✅ Entrega registrada. Factura #{resultado.numero_factura} '
                f'— Total: C$ {resultado.total:,.2f}',
                'success'
            )
        else:
            flash(
                f'✅ Recolección registrada: {resultado.envases_recolectados} envases devueltos.',
                'success'
            )
        return redirect(url_for('chofer.mi_ruta'))

    except ValueError as e:
        logger.warning(f"Regla de negocio no satisfecha en entrega chofer #{id_chofer}: {e}")
        flash(str(e), 'warning')
        return redirect(url_for('chofer.nueva_entrega'))
    except Exception as e:
        logger.error(f"Error inesperado al registrar entrega chofer #{id_chofer}: {e}", exc_info=True)
        flash('Error interno al procesar la entrega. Transacción revertida.', 'danger')
        return redirect(url_for('chofer.nueva_entrega'))


# =============================================================================
# GET /ruta/cierre — ARQUEO / RESUMEN DEL DÍA
# =============================================================================

@chofer_bp.route('/ruta/cierre')
@login_required
@role_required('Chofer')
def cierre_ruta():
    """Vista de arqueo: resumen del día antes de confirmar el cierre de ruta."""
    id_chofer = _get_chofer_id()
    try:
        with get_db_cursor() as (conn, cursor):
            svc = RutaService(cursor)
            ruta = svc.obtener_ruta_activa_hoy(id_chofer)
            if not ruta:
                flash('No hay ruta activa para cerrar.', 'warning')
                return redirect(url_for('chofer.dashboard'))

            entregas = svc.obtener_entregas_de_ruta(ruta['id_ruta'], id_chofer)

        total_recaudado = sum(float(e.get('monto_cobrado', 0)) for e in entregas)

        return render_template(
            'chofer/ruta/cierre.html',
            titulo='Cierre de Ruta',
            ruta=ruta,
            entregas=entregas,
            total_recaudado=total_recaudado,
        )
    except Exception as e:
        logger.error(f"Error en cierre_ruta chofer #{id_chofer}: {e}", exc_info=True)
        flash('Error al cargar el arqueo.', 'danger')
        return redirect(url_for('chofer.mi_ruta'))


# =============================================================================
# POST /ruta/cierre/confirmar — CONFIRMAR CIERRE DE RUTA
# =============================================================================

@chofer_bp.route('/ruta/cierre/confirmar', methods=['POST'])
@login_required
@role_required('Chofer')
def confirmar_cierre():
    """Confirma y cierra la ruta del día calculando los totales finales."""
    id_chofer = _get_chofer_id()
    try:
        with get_db_cursor(commit=True) as (conn, cursor):
            svc = RutaService(cursor)
            resumen = svc.cerrar_ruta_del_dia(id_chofer)

        flash(
            f'🏁 Ruta #{resumen["id_ruta"]} cerrada. '
            f'{resumen["total_entregas"]} entregas — '
            f'C$ {resumen["total_recaudado"]:,.2f} recaudados — '
            f'{resumen["total_envases"]} envases recolectados.',
            'success'
        )
        return redirect(url_for('chofer.historial'))

    except ValueError as e:
        flash(str(e), 'warning')
        return redirect(url_for('chofer.cierre_ruta'))
    except Exception as e:
        logger.error(f"Error al confirmar cierre chofer #{id_chofer}: {e}", exc_info=True)
        flash('Error interno al cerrar la ruta.', 'danger')
        return redirect(url_for('chofer.cierre_ruta'))


# =============================================================================
# GET /historial — HISTORIAL DE RUTAS
# =============================================================================

@chofer_bp.route('/historial')
@login_required
@role_required('Chofer')
def historial():
    """Historial de rutas y entregas del chofer (solo sus datos)."""
    id_chofer = _get_chofer_id()
    try:
        with get_db_cursor() as (conn, cursor):
            svc = RutaService(cursor)
            rutas = svc.obtener_historial(id_chofer)

        return render_template(
            'chofer/historial.html',
            titulo='Mi Historial de Rutas',
            rutas=rutas,
        )
    except Exception as e:
        logger.error(f"Error en historial chofer #{id_chofer}: {e}", exc_info=True)
        flash('Error al cargar el historial.', 'danger')
        return redirect(url_for('chofer.dashboard'))


# =============================================================================
# GET /ruta/<id_ruta>/detalle — DETALLE DE UNA RUTA ESPECÍFICA
# =============================================================================

@chofer_bp.route('/ruta/<int:id_ruta>/detalle')
@login_required
@role_required('Chofer')
def detalle_ruta(id_ruta: int):
    """Detalle de una ruta cerrada específica del chofer."""
    id_chofer = _get_chofer_id()
    try:
        with get_db_cursor() as (conn, cursor):
            svc = RutaService(cursor)
            from app.repositories.ruta_repo import RutaRepository
            ruta_repo = RutaRepository(cursor)
            ruta = ruta_repo.obtener_ruta_por_id(id_ruta, id_chofer)
            if not ruta:
                flash('Ruta no encontrada o no tienes acceso a ella.', 'danger')
                return redirect(url_for('chofer.historial'))
            entregas = svc.obtener_entregas_de_ruta(id_ruta, id_chofer)

        return render_template(
            'chofer/detalle_ruta.html',
            titulo=f'Detalle Ruta #{id_ruta}',
            ruta=ruta,
            entregas=entregas,
        )
    except Exception as e:
        logger.error(f"Error en detalle_ruta #{id_ruta} chofer #{id_chofer}: {e}", exc_info=True)
        flash('Error al cargar el detalle de la ruta.', 'danger')
        return redirect(url_for('chofer.historial'))


# =============================================================================
# API AJAX — PRODUCTOS (para el formulario dinámico de entrega)
# =============================================================================

@chofer_bp.route('/api/productos')
@login_required
@role_required('Chofer')
def api_productos():
    """API JSON de productos activos con stock para el formulario de entrega."""
    with get_db_cursor() as (conn, cursor):
        inv_svc = InventarioService(cursor)
        prods = inv_svc.listar_productos(solo_activos=True)
    return jsonify({'ok': True, 'data': prods})


@chofer_bp.route('/api/vehiculos')
@login_required
@role_required('Chofer')
def api_vehiculos():
    """API JSON de vehículos disponibles para el selector de inicio de ruta."""
    with get_db_cursor() as (conn, cursor):
        vta_svc = VentaService(cursor)
        vehiculos = vta_svc.obtener_vehiculos_disponibles()
    return jsonify({'ok': True, 'data': vehiculos})


@chofer_bp.route('/api/pedido-pendiente/<int:id_cliente>')
@login_required
@role_required('Chofer')
def api_pedido_pendiente(id_cliente: int):
    """
    API JSON: retorna los productos de la última venta asignada a este cliente
    para el vehículo de la ruta activa del chofer.
    Permite auto-cargar el formulario de entrega en campo.
    """
    id_chofer = _get_chofer_id()
    try:
        with get_db_cursor() as (conn, cursor):
            # 1. Obtener el vehículo de la ruta activa
            svc = RutaService(cursor)
            ruta = svc.obtener_ruta_activa_hoy(id_chofer)
            if not ruta:
                return jsonify({'ok': False, 'error': 'No hay ruta activa hoy.'}), 404

            id_vehiculo = ruta['id_vehiculo']

            # 2. Buscar la venta más reciente para este cliente+vehículo
            #    que no haya sido ya procesada en la ruta de hoy (no está en Detalle_Ruta hoy)
            sql = """
                SELECT TOP 1 m.id_movimiento
                FROM Movimiento m
                WHERE m.id_cliente   = ?
                  AND m.id_vehiculo  = ?
                  AND m.tipo_movimiento = 'VENTA'
                  AND m.estado IN ('COMPLETADO', 'PENDIENTE')
                  AND m.id_movimiento NOT IN (
                      SELECT dr.id_movimiento
                      FROM Detalle_Ruta dr
                      INNER JOIN Ruta_Diaria rd ON dr.id_ruta = rd.id_ruta
                      WHERE rd.id_chofer = ?
                        AND rd.fecha = CAST(GETDATE() AS DATE)
                  )
                ORDER BY m.fecha_hora DESC
            """
            cursor.execute(sql, (id_cliente, id_vehiculo, id_chofer))
            row = cursor.fetchone()

            if not row:
                return jsonify({'ok': True, 'tiene_pedido': False, 'productos': []})

            id_movimiento = row[0]

            # 3. Cargar las líneas de detalle con nombre y precio
            sql_det = """
                SELECT
                    dm.id_producto,
                    p.nombre        AS nombre,
                    p.codigo        AS codigo,
                    p.precio_venta  AS precio_venta,
                    p.stock_bodega  AS stock_bodega,
                    dm.cantidad,
                    dm.tipo_operacion,
                    dm.precio_unitario
                FROM Detalle_Movimiento dm
                INNER JOIN Producto p ON dm.id_producto = p.id_producto
                WHERE dm.id_movimiento = ?
                ORDER BY dm.id_detalle ASC
            """
            cursor.execute(sql_det, (id_movimiento,))
            cols = [c[0] for c in cursor.description]
            productos = [dict(zip(cols, r)) for r in cursor.fetchall()]

        return jsonify({
            'ok': True,
            'tiene_pedido': True,
            'id_movimiento_ref': id_movimiento,
            'productos': productos
        })

    except Exception as e:
        logger.error(f"Error en api_pedido_pendiente cliente #{id_cliente}: {e}", exc_info=True)
        return jsonify({'ok': False, 'error': 'Error interno'}), 500

