# =============================================================================
# app/routes/productos_routes.py - Blueprint de Productos y Catálogo
#
# PRINCIPIO S (SRP): Recibe peticiones HTTP de productos, delega al servicio y responde.
# PRINCIPIO D (DIP): Inyecta el cursor al InventarioService sin acoplarse a SQL.
# =============================================================================

import logging
from flask import Blueprint, render_template, request, redirect, url_for, jsonify, flash

from app.utils.db_connection import get_db_cursor
from app.utils.decorators import (
    login_required, role_required,
    ROL_ADMIN, ROL_VENDEDOR, ROL_BODEGUERO, ROL_CHOFER,
)
from app.services.inventario_service import InventarioService

logger = logging.getLogger(__name__)

productos_bp = Blueprint('productos', __name__)


# -----------------------------------------------------------------------------
# LISTADO DE PRODUCTOS
# -----------------------------------------------------------------------------

@productos_bp.route('/')
@login_required
@role_required(ROL_ADMIN, ROL_VENDEDOR, ROL_BODEGUERO)
def index():
    """Lista todos los productos activos con opción de filtro por categoría."""
    id_categoria_str = request.args.get('categoria')
    id_categoria = int(id_categoria_str) if id_categoria_str and id_categoria_str.isdigit() else None

    with get_db_cursor() as (conn, cursor):
        servicio = InventarioService(cursor)
        categorias = servicio.listar_categorias()
        productos = servicio.listar_productos(id_categoria=id_categoria, solo_activos=True)

    return render_template(
        'productos/index.html',
        productos=productos,
        categorias=categorias,
        categoria_seleccionada=id_categoria,
        titulo='Catálogo de Productos'
    )


# -----------------------------------------------------------------------------
# NUEVO PRODUCTO
# -----------------------------------------------------------------------------

@productos_bp.route('/nuevo', methods=['GET', 'POST'])
@login_required
@role_required(ROL_ADMIN, ROL_BODEGUERO)
def nuevo():
    """Muestra el formulario y procesa la creación de un nuevo producto."""
    if request.method == 'POST':
        datos = {
            'codigo': request.form.get('codigo', ''),
            'nombre': request.form.get('nombre', ''),
            'id_categoria': request.form.get('id_categoria'),
            'descripcion': request.form.get('descripcion', ''),
            'precio_venta': request.form.get('precio_venta', 0),
            'precio_costo': request.form.get('precio_costo', 0),
            'valor_garantia_envase': request.form.get('valor_garantia_envase', 0),
            'stock_bodega': request.form.get('stock_bodega', 0),
            'estado': True
        }

        try:
            with get_db_cursor(commit=True) as (conn, cursor):
                servicio = InventarioService(cursor)
                nuevo_id = servicio.registrar_producto(datos)

            flash(f"Producto '{datos['nombre']}' registrado exitosamente (Código: {datos['codigo']}).", 'success')
            return redirect(url_for('productos.index'))

        except ValueError as e:
            flash(str(e), 'warning')
        except Exception as e:
            logger.error(f"Error al registrar producto: {e}", exc_info=True)
            flash('Error interno al registrar el producto.', 'danger')

    with get_db_cursor() as (conn, cursor):
        servicio = InventarioService(cursor)
        categorias = servicio.listar_categorias()

    return render_template(
        'productos/formulario.html',
        producto=None,
        categorias=categorias,
        modo='nuevo',
        titulo='Nuevo Producto'
    )


# -----------------------------------------------------------------------------
# EDITAR PRODUCTO
# -----------------------------------------------------------------------------

@productos_bp.route('/editar/<int:id_producto>', methods=['GET', 'POST'])
@login_required
@role_required(ROL_ADMIN, ROL_BODEGUERO)
def editar(id_producto: int):
    """Muestra el formulario y procesa la actualización de un producto."""
    if request.method == 'POST':
        datos = {
            'codigo': request.form.get('codigo', ''),
            'nombre': request.form.get('nombre', ''),
            'id_categoria': request.form.get('id_categoria'),
            'descripcion': request.form.get('descripcion', ''),
            'precio_venta': request.form.get('precio_venta', 0),
            'precio_costo': request.form.get('precio_costo', 0),
            'valor_garantia_envase': request.form.get('valor_garantia_envase', 0),
            'stock_bodega': request.form.get('stock_bodega', 0),
            'estado': 1 if request.form.get('estado') in ('1', 'on', 'true') else 0
        }

        try:
            with get_db_cursor(commit=True) as (conn, cursor):
                servicio = InventarioService(cursor)
                servicio.modificar_producto(id_producto, datos)

            flash(f"Producto '{datos['nombre']}' actualizado exitosamente.", 'success')
            return redirect(url_for('productos.index'))

        except ValueError as e:
            flash(str(e), 'warning')
        except Exception as e:
            logger.error(f"Error al actualizar producto #{id_producto}: {e}", exc_info=True)
            flash('Error interno al actualizar el producto.', 'danger')

    with get_db_cursor() as (conn, cursor):
        servicio = InventarioService(cursor)
        producto = servicio.obtener_producto(id_producto)
        categorias = servicio.listar_categorias()

    if not producto:
        flash(f"El producto #{id_producto} no fue encontrado.", 'danger')
        return redirect(url_for('productos.index'))

    return render_template(
        'productos/formulario.html',
        producto=producto,
        categorias=categorias,
        modo='editar',
        titulo=f"Editar Producto - {producto['nombre']}"
    )


# -----------------------------------------------------------------------------
# ELIMINAR PRODUCTO (DESACTIVACIÓN LÓGICA)
# -----------------------------------------------------------------------------

@productos_bp.route('/eliminar/<int:id_producto>', methods=['POST'])
@login_required
@role_required(ROL_ADMIN)
def eliminar(id_producto: int):
    """Realiza la desactivación lógica del producto."""
    try:
        with get_db_cursor(commit=True) as (conn, cursor):
            servicio = InventarioService(cursor)
            servicio.eliminar_producto(id_producto)

        flash('Producto desactivado correctamente.', 'info')
    except ValueError as e:
        flash(str(e), 'warning')
    except Exception as e:
        logger.error(f"Error al eliminar producto #{id_producto}: {e}", exc_info=True)
        flash('Error al desactivar el producto.', 'danger')

    return redirect(url_for('productos.index'))


# -----------------------------------------------------------------------------
# API JSON (CONSULTA AJAX)
# -----------------------------------------------------------------------------

@productos_bp.route('/api/stock/<int:id_producto>', methods=['GET'])
@login_required
@role_required(ROL_ADMIN, ROL_VENDEDOR, ROL_BODEGUERO)
def api_stock(id_producto: int):
    """Retorna información de stock y precios de un producto en formato JSON."""
    try:
        with get_db_cursor() as (conn, cursor):
            servicio = InventarioService(cursor)
            info = servicio.obtener_stock_en_tiempo_real(id_producto)
        return jsonify({'ok': True, 'data': info})
    except ValueError as e:
        return jsonify({'ok': False, 'error': str(e)}), 404
    except Exception as e:
        logger.error(f"Error en API stock producto #{id_producto}: {e}")
        return jsonify({'ok': False, 'error': 'Error interno de servidor'}), 500


# -----------------------------------------------------------------------------
# GESTIÓN DE CATEGORÍAS (LISTADO, CREACIÓN, EDICIÓN Y ELIMINACIÓN)
# -----------------------------------------------------------------------------

@productos_bp.route('/categorias', methods=['GET'])
@login_required
@role_required(ROL_ADMIN, ROL_BODEGUERO)
def categorias():
    """Muestra el listado de categorías o retorna JSON."""
    format_req = request.args.get('format', '').lower()
    with get_db_cursor() as (conn, cursor):
        servicio = InventarioService(cursor)
        cats = servicio.listar_categorias_con_conteo()

    if format_req == 'json' or request.is_json:
        return jsonify({'ok': True, 'categorias': cats})

    return render_template(
        'productos/categorias.html',
        categorias=cats,
        titulo='Gestión de Categorías'
    )


@productos_bp.route('/categorias/nueva', methods=['POST'])
@login_required
@role_required(ROL_ADMIN, ROL_BODEGUERO)
def crear_categoria():
    """Crea una nueva categoría tanto vía AJAX (JSON/Form) como submit tradicional."""
    es_ajax = request.is_json or request.headers.get('X-Requested-With') == 'XMLHttpRequest'
    datos = request.get_json(silent=True) or request.form
    nombre = datos.get('nombre', '').strip()

    try:
        with get_db_cursor(commit=True) as (conn, cursor):
            servicio = InventarioService(cursor)
            resultado = servicio.crear_categoria(nombre)

        if es_ajax:
            return jsonify({'ok': True, 'data': resultado})

        flash(resultado['mensaje'], 'success')
    except ValueError as e:
        if es_ajax:
            return jsonify({'ok': False, 'error': str(e)}), 400
        flash(str(e), 'warning')
    except Exception as e:
        logger.error(f"Error al crear categoría: {e}", exc_info=True)
        if es_ajax:
            return jsonify({'ok': False, 'error': 'Error interno al registrar la categoría.'}), 500
        flash('Ocurrió un error inesperado al registrar la categoría.', 'danger')

    return redirect(url_for('productos.categorias'))


@productos_bp.route('/categorias/<int:id_categoria>/editar', methods=['POST'])
@login_required
@role_required(ROL_ADMIN, ROL_BODEGUERO)
def editar_categoria(id_categoria: int):
    """Actualiza el nombre de una categoría existente."""
    es_ajax = request.is_json or request.headers.get('X-Requested-With') == 'XMLHttpRequest'
    datos = request.get_json(silent=True) or request.form
    nombre = datos.get('nombre', '').strip()

    try:
        with get_db_cursor(commit=True) as (conn, cursor):
            servicio = InventarioService(cursor)
            resultado = servicio.actualizar_categoria(id_categoria, nombre)

        if es_ajax:
            return jsonify({'ok': True, 'data': resultado})

        flash(resultado['mensaje'], 'success')
    except ValueError as e:
        if es_ajax:
            return jsonify({'ok': False, 'error': str(e)}), 400
        flash(str(e), 'warning')
    except Exception as e:
        logger.error(f"Error al actualizar categoría #{id_categoria}: {e}", exc_info=True)
        if es_ajax:
            return jsonify({'ok': False, 'error': 'Error interno al actualizar la categoría.'}), 500
        flash('Ocurrió un error inesperado al actualizar la categoría.', 'danger')

    return redirect(url_for('productos.categorias'))


@productos_bp.route('/categorias/<int:id_categoria>/eliminar', methods=['POST'])
@login_required
@role_required(ROL_ADMIN)
def eliminar_categoria(id_categoria: int):
    """Elimina una categoría si no tiene productos asociados."""
    es_ajax = request.is_json or request.headers.get('X-Requested-With') == 'XMLHttpRequest'

    try:
        with get_db_cursor(commit=True) as (conn, cursor):
            servicio = InventarioService(cursor)
            resultado = servicio.eliminar_categoria(id_categoria)

        if es_ajax:
            return jsonify({'ok': True, 'data': resultado})

        flash(resultado['mensaje'], 'success')
    except ValueError as e:
        if es_ajax:
            return jsonify({'ok': False, 'error': str(e)}), 400
        flash(str(e), 'warning')
    except Exception as e:
        logger.error(f"Error al eliminar categoría #{id_categoria}: {e}", exc_info=True)
        if es_ajax:
            return jsonify({'ok': False, 'error': 'Error interno al eliminar la categoría.'}), 500
        flash('Ocurrió un error inesperado al eliminar la categoría.', 'danger')

    return redirect(url_for('productos.categorias'))
