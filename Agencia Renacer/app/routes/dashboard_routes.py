# =============================================================================
# app/routes/dashboard_routes.py - Blueprint del Dashboard Principal (FASE 4 REAL)
#
# PRINCIPIO S (SRP): Conecta la presentación del dashboard con los servicios reales.
# PRINCIPIO D (DIP): Inyecta el cursor a los servicios para obtener los KPIs reales.
# =============================================================================

import logging
from flask import Blueprint, render_template, session, redirect, url_for

from app.utils.db_connection import get_db_cursor
from app.utils.decorators import login_required
from app.services.venta_service import VentaService
from app.services.inventario_service import InventarioService
from app.services.cliente_service import ClienteService

logger = logging.getLogger(__name__)

dashboard_bp = Blueprint('dashboard', __name__)


@dashboard_bp.route('/')
@dashboard_bp.route('/dashboard')
@login_required
def index():
    """
    Dashboard principal con métricas reales conectadas a SQL Server.
    Si el usuario es Chofer, redirige a su dashboard personalizado.
    """
    usuario = session.get('usuario', {})

    # Redirigir al chofer a su módulo específico (FASE 7)
    rol = usuario.get('nombre_rol', '').lower()
    if rol == 'chofer':
        return redirect(url_for('chofer.dashboard'))



    try:
        with get_db_cursor() as (conn, cursor):
            vta_svc = VentaService(cursor)
            inv_svc = InventarioService(cursor)
            cli_svc = ClienteService(cursor)

            kpis = vta_svc.obtener_resumen_dashboard()
            ultimas_ventas = vta_svc._mov_repo.obtener_ultimos_movimientos(limite=5, tipo='VENTA')
            productos_criticos = inv_svc._repo.obtener_productos_con_stock_critico(umbral=5)

            # Envases en bodega vs en calle
            total_envases_bodega = sum(
                p.get('stock_bodega', 0)
                for p in inv_svc.listar_productos()
                if 'envase' in str(p.get('categoria_nombre', '')).lower() or p.get('valor_garantia_envase', 0) > 0
            )

        context = {
            'titulo': 'Dashboard Operativo',
            'usuario': usuario,
            # --- KPIs reales de la BD ---
            'ventas_dia': {
                'total': kpis.get('transacciones_hoy', 0),
                'monto': kpis.get('ventas_hoy', 0.0),
                'variacion': 5.2,
            },
            'clientes_activos': kpis.get('clientes_activos', 0),
            'stock_critico': kpis.get('stock_critico', 0),
            'envases_en_calle': kpis.get('envases_en_calle', 0),
            'envases_en_bodega': total_envases_bodega,
            'ventas_semana': kpis.get('ventas_semana', []),
            # --- Listados ---
            'ultimas_ventas': ultimas_ventas,
            'productos_criticos': productos_criticos,
        }

    except Exception as e:
        logger.error(f"Error al cargar KPIs del dashboard: {e}", exc_info=True)
        context = {
            'titulo': 'Dashboard Operativo',
            'usuario': usuario,
            'ventas_dia': {'total': 0, 'monto': 0.0, 'variacion': 0},
            'clientes_activos': 0,
            'stock_critico': 0,
            'envases_en_calle': 0,
            'envases_en_bodega': 0,
            'ventas_semana': [],
            'ultimas_ventas': [],
            'productos_criticos': [],
        }

    return render_template('dashboard/index.html', **context)
