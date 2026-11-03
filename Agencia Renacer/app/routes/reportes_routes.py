# =============================================================================
# app/routes/reportes_routes.py - Blueprint de Reportes Gerenciales y Fiscales
#
# PRINCIPIO S (SRP): Presenta los reportes analíticos de Ventas, Envases en calle
#                    e Inventario valorizado.
# PRINCIPIO D (DIP): Delega la extracción de datos al FacturaService.
# =============================================================================

import logging
from flask import Blueprint, render_template, request
from datetime import datetime, timedelta

from app.utils.db_connection import get_db_cursor
from app.utils.validators import fecha_valida
from app.utils.decorators import (
    login_required, role_required,
    ROL_ADMIN, ROL_VENDEDOR, ROL_BODEGUERO, ROL_CHOFER,
)
from app.services.factura_service import FacturaService

logger = logging.getLogger(__name__)

reportes_bp = Blueprint('reportes', __name__)


# -----------------------------------------------------------------------------
# ÍNDICE GENERAL DE REPORTES (GET)
# -----------------------------------------------------------------------------

@reportes_bp.route('/')
@login_required
@role_required(ROL_ADMIN, ROL_VENDEDOR, ROL_BODEGUERO)
def index():
    """Panel central de acceso a los reportes gerenciales."""
    return render_template(
        'reportes/index.html',
        titulo='Centro de Reportes Gerenciales'
    )


# -----------------------------------------------------------------------------
# REPORTE DE VENTAS DEL DÍA / POR PERÍODO (GET)
# -----------------------------------------------------------------------------

@reportes_bp.route('/ventas_dia')
@login_required
@role_required(ROL_ADMIN, ROL_VENDEDOR)
def ventas_dia():
    """Reporte detallado de ventas y facturación DGI por rango de fechas."""
    hoy = datetime.now().strftime('%Y-%m-%d')
    hace_30_dias = (datetime.now() - timedelta(days=30)).strftime('%Y-%m-%d')

    # Validar las fechas: si no tienen formato AAAA-MM-DD se usa el rango por defecto
    fecha_inicio = fecha_valida(request.args.get('fecha_inicio'), hace_30_dias)
    fecha_fin = fecha_valida(request.args.get('fecha_fin'), hoy)

    with get_db_cursor() as (conn, cursor):
        servicio = FacturaService(cursor)
        datos = servicio.generar_reporte_ventas_dia(fecha_inicio, fecha_fin)
        empresa = servicio._repo.obtener_configuracion_empresa()

    return render_template(
        'reportes/ventas_dia.html',
        reporte=datos,
        empresa=empresa,
        fecha_inicio=fecha_inicio,
        fecha_fin=fecha_fin,
        ahora=datetime.now(),
        titulo='Reporte de Ventas y Facturación'
    )


# -----------------------------------------------------------------------------
# REPORTE DE ENVASES EN CALLE (GET)
# -----------------------------------------------------------------------------

@reportes_bp.route('/envases_calle')
@login_required
@role_required(ROL_ADMIN, ROL_VENDEDOR)
def envases_calle():
    """Reporte de control de envases retornables en posesión de clientes."""
    with get_db_cursor() as (conn, cursor):
        servicio = FacturaService(cursor)
        datos = servicio.generar_reporte_envases_calle()

    return render_template(
        'reportes/envases_calle.html',
        reporte=datos,
        titulo='Reporte de Envases Retornables en Calle'
    )


# -----------------------------------------------------------------------------
# REPORTE DE INVENTARIO VALORIZADO (GET)
# -----------------------------------------------------------------------------

@reportes_bp.route('/inventario')
@login_required
@role_required(ROL_ADMIN, ROL_BODEGUERO)
def inventario():
    """Reporte de stock actual en bodega y valorización financiera."""
    with get_db_cursor() as (conn, cursor):
        servicio = FacturaService(cursor)
        datos = servicio.generar_reporte_inventario()

    return render_template(
        'reportes/inventario.html',
        reporte=datos,
        titulo='Reporte de Inventario y Valorización'
    )
