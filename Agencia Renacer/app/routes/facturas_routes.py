# =============================================================================
# app/routes/facturas_routes.py - Blueprint de Facturación Fiscal DGI
#
# PRINCIPIO S (SRP): Recibe peticiones HTTP de facturación, delega a FacturaService
#                    y responde. Cero SQL directo en las rutas.
# PRINCIPIO D (DIP): Inyecta el cursor pyodbc al FacturaService.
# =============================================================================

import logging
from flask import (
    Blueprint, render_template, request, redirect,
    url_for, jsonify, flash, session
)

from app.utils.db_connection import get_db_cursor
from app.utils.validators import fecha_valida
from app.utils.decorators import (
    login_required, role_required,
    ROL_ADMIN, ROL_VENDEDOR, ROL_BODEGUERO, ROL_CHOFER,
)
from app.services.factura_service import FacturaService

logger = logging.getLogger(__name__)

facturas_bp = Blueprint('facturas', __name__)


# -----------------------------------------------------------------------------
# HISTORIAL DE FACTURAS (GET)
# -----------------------------------------------------------------------------

@facturas_bp.route('/')
@facturas_bp.route('/historial')
@login_required
@role_required(ROL_ADMIN, ROL_VENDEDOR)
def index():
    """Lista todos los comprobantes fiscales con filtros por fecha y estado."""
    # Validar las fechas para que un valor inválido no provoque un error en la consulta
    fecha_inicio = fecha_valida(request.args.get('fecha_inicio'))
    fecha_fin = fecha_valida(request.args.get('fecha_fin'))
    estado = request.args.get('estado')
    if estado not in ('EMITIDA', 'ANULADA', 'PAGADA'):
        estado = None

    with get_db_cursor() as (conn, cursor):
        servicio = FacturaService(cursor)
        facturas = servicio.listar_facturas(
            fecha_inicio=fecha_inicio,
            fecha_fin=fecha_fin,
            estado=estado
        )

    return render_template(
        'facturas/historial.html',
        facturas=facturas,
        fecha_inicio=fecha_inicio,
        fecha_fin=fecha_fin,
        estado_seleccionado=estado,
        titulo='Historial de Facturas Fiscales'
    )


# -----------------------------------------------------------------------------
# VER FACTURA (GET)
# -----------------------------------------------------------------------------

@facturas_bp.route('/ver/<int:id_factura>')
@login_required
@role_required(ROL_ADMIN, ROL_VENDEDOR)
def ver(id_factura: int):
    """Muestra la factura fiscal dentro del layout base de la aplicación."""
    try:
        with get_db_cursor() as (conn, cursor):
            servicio = FacturaService(cursor)
            datos = servicio.obtener_factura_completa(id_factura)

        return render_template(
            'facturas/ver.html',
            factura=datos['factura'],
            empresa=datos['empresa'],
            detalles=datos['detalles'],
            titulo=f"Factura #{datos['factura']['numero_factura']}"
        )
    except ValueError as e:
        flash(str(e), 'warning')
        return redirect(url_for('facturas.index'))
    except Exception as e:
        logger.error(f"Error al consultar factura #{id_factura}: {e}", exc_info=True)
        flash('Error interno al consultar la factura.', 'danger')
        return redirect(url_for('facturas.index'))


# -----------------------------------------------------------------------------
# IMPRIMIR FACTURA (GET) - LAYOUT INDEPENDIENTE
# -----------------------------------------------------------------------------

@facturas_bp.route('/imprimir/<int:id_factura>')
@login_required
@role_required(ROL_ADMIN, ROL_VENDEDOR)
def imprimir(id_factura: int):
    """
    Renderiza la factura en un layout 100% independiente y limpio,
    optimizado para impresión física o guardado en PDF (Ctrl+P).
    """
    try:
        with get_db_cursor() as (conn, cursor):
            servicio = FacturaService(cursor)
            datos = servicio.obtener_factura_completa(id_factura)

        return render_template(
            'facturas/imprimir.html',
            factura=datos['factura'],
            empresa=datos['empresa'],
            detalles=datos['detalles']
        )
    except ValueError as e:
        flash(str(e), 'warning')
        return redirect(url_for('facturas.index'))
    except Exception as e:
        logger.error(f"Error al cargar formato de impresión factura #{id_factura}: {e}", exc_info=True)
        flash('Error al preparar la impresión de la factura.', 'danger')
        return redirect(url_for('facturas.index'))


# -----------------------------------------------------------------------------
# ANULAR FACTURA (POST)
# -----------------------------------------------------------------------------

@facturas_bp.route('/anular/<int:id_factura>', methods=['POST'])
@login_required
@role_required(ROL_ADMIN)
def anular(id_factura: int):
    """Procesa la anulación fiscal de una factura."""
    motivo = request.form.get('motivo', '').strip()
    id_usuario = session['usuario']['id_usuario']

    try:
        with get_db_cursor(commit=True) as (conn, cursor):
            servicio = FacturaService(cursor)
            servicio.anular_factura(id_factura, motivo, id_usuario)

        flash(f"La factura #{id_factura} fue anulada correctamente.", 'info')
    except ValueError as e:
        flash(str(e), 'warning')
    except Exception as e:
        logger.error(f"Error al anular factura #{id_factura}: {e}", exc_info=True)
        flash('Error interno al procesar la anulación fiscal.', 'danger')

    return redirect(url_for('facturas.ver', id_factura=id_factura))
