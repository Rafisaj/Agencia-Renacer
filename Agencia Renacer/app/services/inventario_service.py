# =============================================================================
# app/services/inventario_service.py - Servicio de Inventario y Catálogo
#
# PRINCIPIO S (SRP): Lógica de negocio para productos y categorías.
# PRINCIPIO D (DIP): Recibe el cursor/repositorio inyectado.
# =============================================================================

import logging
from typing import Optional, List, Dict, Any
import pyodbc

from app.repositories.inventario_repo import InventarioRepository
from app.models.producto import Producto
from app.models.categoria import Categoria

logger = logging.getLogger(__name__)


class InventarioService:
    """Servicio con las reglas de negocio para el catálogo de productos e inventario."""

    def __init__(self, cursor: pyodbc.Cursor):
        self._repo = InventarioRepository(cursor)

    # -------------------------------------------------------------------------
    # CATEGORIAS
    # -------------------------------------------------------------------------

    def listar_categorias(self) -> List[Dict[str, Any]]:
        """Retorna la lista de todas las categorías disponibles."""
        return self._repo.obtener_categorias()

    def listar_categorias_con_conteo(self) -> List[Dict[str, Any]]:
        """Retorna categorías junto con el conteo de productos asociados."""
        return self._repo.obtener_categorias_con_conteo()

    def obtener_categoria(self, id_categoria: int) -> Optional[Dict[str, Any]]:
        return self._repo.obtener_categoria_por_id(id_categoria)

    def crear_categoria(self, nombre: str) -> Dict[str, Any]:
        """Crea una nueva categoría previa validación."""
        nombre_limpio = (nombre or '').strip()
        if not nombre_limpio:
            raise ValueError('El nombre de la categoría es requerido.')
        if len(nombre_limpio) > 50:
            raise ValueError('El nombre no puede exceder los 50 caracteres.')
        if self._repo.existe_categoria_por_nombre(nombre_limpio):
            raise ValueError(f"Ya existe una categoría llamada '{nombre_limpio}'.")

        id_cat = self._repo.crear_categoria(nombre_limpio)
        logger.info("Categoría '%s' creada con ID %d.", nombre_limpio, id_cat)
        return {
            'id_categoria': id_cat,
            'nombre': nombre_limpio,
            'mensaje': f"Categoría '{nombre_limpio}' creada exitosamente."
        }

    def actualizar_categoria(self, id_categoria: int, nombre: str) -> Dict[str, Any]:
        """Actualiza el nombre de una categoría existente."""
        nombre_limpio = (nombre or '').strip()
        if not nombre_limpio:
            raise ValueError('El nombre de la categoría es requerido.')
        if len(nombre_limpio) > 50:
            raise ValueError('El nombre no puede exceder los 50 caracteres.')

        cat_actual = self._repo.obtener_categoria_por_id(id_categoria)
        if not cat_actual:
            raise ValueError('La categoría especificada no existe.')

        if self._repo.existe_categoria_por_nombre(nombre_limpio, excluir_id=id_categoria):
            raise ValueError(f"Ya existe otra categoría llamada '{nombre_limpio}'.")

        actualizado = self._repo.actualizar_categoria(id_categoria, nombre_limpio)
        if not actualizado:
            raise ValueError('No se pudieron guardar los cambios en la categoría.')

        logger.info("Categoría ID %d actualizada a '%s'.", id_categoria, nombre_limpio)
        return {
            'id_categoria': id_categoria,
            'nombre': nombre_limpio,
            'mensaje': f"Categoría actualizada a '{nombre_limpio}' correctamente."
        }

    def eliminar_categoria(self, id_categoria: int) -> Dict[str, Any]:
        """Elimina una categoría si no tiene productos asociados."""
        cat_actual = self._repo.obtener_categoria_por_id(id_categoria)
        if not cat_actual:
            raise ValueError('La categoría especificada no existe.')

        total_prods = self._repo.contar_productos_por_categoria(id_categoria)
        if total_prods > 0:
            raise ValueError(
                f"No se puede eliminar '{cat_actual['nombre']}' porque tiene {total_prods} producto(s) asociado(s). "
                "Reasigne o desactive los productos antes de eliminarla."
            )

        self._repo.eliminar_categoria(id_categoria)
        logger.info("Categoría ID %d ('%s') eliminada.", id_categoria, cat_actual['nombre'])
        return {
            'id_categoria': id_categoria,
            'mensaje': f"Categoría '{cat_actual['nombre']}' eliminada exitosamente."
        }

    # -------------------------------------------------------------------------
    # PRODUCTOS
    # -------------------------------------------------------------------------

    def listar_productos(
        self,
        id_categoria: Optional[int] = None,
        solo_activos: bool = True
    ) -> List[Dict[str, Any]]:
        """
        Retorna la lista de productos enriquecida con la clasificación del estado de stock:
        - 'optimo': stock > 10 (Verde)
        - 'medio': stock entre 5 y 10 (Amarillo)
        - 'critico': stock < 5 (Rojo)
        """
        productos = self._repo.obtener_productos(id_categoria=id_categoria, solo_activos=solo_activos)
        for p in productos:
            stock = p.get('stock_bodega', 0)
            if stock > 10:
                p['nivel_stock'] = 'optimo'
                p['badge_class'] = 'bg-success'
                p['badge_text'] = 'Óptimo'
            elif stock >= 5:
                p['nivel_stock'] = 'medio'
                p['badge_class'] = 'bg-warning text-dark'
                p['badge_text'] = 'Medio'
            else:
                p['nivel_stock'] = 'critico'
                p['badge_class'] = 'bg-danger'
                p['badge_text'] = 'Crítico'

            # Flag de retornabilidad
            p['es_retornable'] = (
                p.get('valor_garantia_envase', 0) > 0
                or 'retornable' in str(p.get('categoria_nombre', '')).lower()
                or 'envase' in str(p.get('categoria_nombre', '')).lower()
            )
        return productos

    def obtener_producto(self, id_producto: int) -> Optional[Dict[str, Any]]:
        """Retorna los datos de un producto por su identificador."""
        producto = self._repo.obtener_producto_por_id(id_producto)
        if producto:
            stock = producto.get('stock_bodega', 0)
            if stock > 10:
                producto['nivel_stock'] = 'optimo'
                producto['badge_class'] = 'bg-success'
            elif stock >= 5:
                producto['nivel_stock'] = 'medio'
                producto['badge_class'] = 'bg-warning text-dark'
            else:
                producto['nivel_stock'] = 'critico'
                producto['badge_class'] = 'bg-danger'
        return producto

    def registrar_producto(self, datos: Dict[str, Any]) -> int:
        """
        Valida las reglas de negocio e inserta un nuevo producto:
        - Código obligatorio y único.
        - Nombre obligatorio (mínimo 2 caracteres).
        - Precios mayores o iguales a 0.
        - Categoría existente.
        """
        codigo = str(datos.get('codigo', '')).strip().upper()
        nombre = str(datos.get('nombre', '')).strip()

        if not codigo:
            raise ValueError("El código del producto es obligatorio.")
        if len(nombre) < 2:
            raise ValueError("El nombre del producto debe tener al menos 2 caracteres.")

        # Validar unicidad del código
        existente = self._repo.obtener_producto_por_codigo(codigo)
        if existente:
            raise ValueError(f"Ya existe un producto con el código '{codigo}' ({existente['nombre']}).")

        # Validar precios numéricos no negativos
        try:
            precio_venta = float(datos.get('precio_venta', 0))
            precio_costo = float(datos.get('precio_costo', 0))
            valor_garantia = float(datos.get('valor_garantia_envase', 0))
            stock_bodega = int(datos.get('stock_bodega', 0))
            id_categoria = int(datos.get('id_categoria', 1))
        except (ValueError, TypeError):
            raise ValueError("Los valores numéricos de precio, costo, garantía o stock no son válidos.")

        if precio_venta < 0 or precio_costo < 0 or valor_garantia < 0:
            raise ValueError("Los precios y garantías no pueden ser valores negativos.")

        if stock_bodega < 0:
            raise ValueError("El stock inicial no puede ser negativo.")

        categoria = self._repo.obtener_categoria_por_id(id_categoria)
        if not categoria:
            raise ValueError("La categoría seleccionada no existe.")

        datos_procesados = {
            'id_categoria': id_categoria,
            'codigo': codigo,
            'nombre': nombre,
            'descripcion': datos.get('descripcion', '').strip() or None,
            'precio_venta': precio_venta,
            'precio_costo': precio_costo,
            'valor_garantia_envase': valor_garantia,
            'stock_bodega': stock_bodega,
            'estado': True
        }

        return self._repo.crear_producto(datos_procesados)

    def modificar_producto(self, id_producto: int, datos: Dict[str, Any]) -> bool:
        """
        Valida y actualiza los datos de un producto existente.
        """
        producto_actual = self._repo.obtener_producto_por_id(id_producto)
        if not producto_actual:
            raise ValueError(f"No se encontró el producto #{id_producto}.")

        codigo = str(datos.get('codigo', '')).strip().upper()
        nombre = str(datos.get('nombre', '')).strip()

        if not codigo:
            raise ValueError("El código del producto es obligatorio.")
        if len(nombre) < 2:
            raise ValueError("El nombre del producto no puede estar vacío.")

        # Validar unicidad de código excluyendo este producto
        existente = self._repo.obtener_producto_por_codigo(codigo, excluir_id=id_producto)
        if existente:
            raise ValueError(f"Ya existe otro producto con el código '{codigo}'.")

        try:
            precio_venta = float(datos.get('precio_venta', 0))
            precio_costo = float(datos.get('precio_costo', 0))
            valor_garantia = float(datos.get('valor_garantia_envase', 0))
            stock_bodega = int(datos.get('stock_bodega', producto_actual['stock_bodega']))
            id_categoria = int(datos.get('id_categoria', producto_actual['id_categoria']))
            estado = bool(int(datos.get('estado', 1))) if isinstance(datos.get('estado'), (int, str)) else bool(datos.get('estado', True))
        except (ValueError, TypeError):
            raise ValueError("Los valores numéricos ingresados no tienen un formato válido.")

        if precio_venta < 0 or precio_costo < 0 or valor_garantia < 0:
            raise ValueError("Los precios y garantías no pueden ser negativos.")

        if stock_bodega < 0:
            raise ValueError("El stock no puede ser negativo.")

        datos_procesados = {
            'id_categoria': id_categoria,
            'codigo': codigo,
            'nombre': nombre,
            'descripcion': datos.get('descripcion', '').strip() or None,
            'precio_venta': precio_venta,
            'precio_costo': precio_costo,
            'valor_garantia_envase': valor_garantia,
            'stock_bodega': stock_bodega,
            'estado': estado
        }

        return self._repo.actualizar_producto(id_producto, datos_procesados)

    def eliminar_producto(self, id_producto: int) -> bool:
        """
        Aplica borrado lógico verificando reglas de negocio:
        - Si tiene stock mayor a 0 o movimientos asociados, se desactiva.
        """
        producto = self._repo.obtener_producto_por_id(id_producto)
        if not producto:
            raise ValueError(f"No se encontró el producto #{id_producto}.")

        # Desactivación lógica segura
        return self._repo.eliminar_producto(id_producto)

    def verificar_stock_suficiente(self, id_producto: int, cantidad: int) -> bool:
        """Verifica si hay stock suficiente en bodega para cubrir una cantidad solicitada."""
        stock = self._repo.obtener_stock_por_id(id_producto)
        if stock is None:
            return False
        return stock >= cantidad

    def ajustar_inventario(
        self,
        id_producto: int,
        cantidad: int,
        tipo_ajuste: str,
        id_usuario: int,
        motivo: str
    ) -> int:
        """
        Realiza un ajuste manual de inventario (merma, daño, reposición inicial)
        con registro estricto en el Kardex.
        tipo_ajuste: 'ENTRADA' o 'SALIDA'
        """
        if cantidad <= 0:
            raise ValueError("La cantidad a ajustar debe ser mayor a 0.")

        producto = self._repo.obtener_producto_por_id(id_producto)
        if not producto:
            raise ValueError(f"Producto #{id_producto} no encontrado.")

        from app.repositories.movimiento_repo import MovimientoRepository
        mov_repo = MovimientoRepository(self._repo._cursor)

        stock_resultante = mov_repo.actualizar_stock_producto(
            id_producto=id_producto,
            cantidad=cantidad,
            tipo_operacion=tipo_ajuste.upper()
        )

        mov_repo.crear_kardex(
            id_producto=id_producto,
            tipo_movimiento=tipo_ajuste.upper(),
            cantidad=cantidad,
            stock_resultante=stock_resultante,
            id_movimiento_referencia=None,
            id_usuario=id_usuario,
            motivo=f"Ajuste manual ({tipo_ajuste}): {motivo}"
        )

        return stock_resultante

