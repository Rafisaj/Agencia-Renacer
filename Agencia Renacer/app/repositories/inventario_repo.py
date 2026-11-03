# =============================================================================
# app/repositories/inventario_repo.py - Repositorio de Inventario y Productos
#
# PRINCIPIO S (SRP): Solo ejecuta sentencias SQL para las tablas Producto y Categoria.
# PRINCIPIO D (DIP): Recibe el cursor activo inyectado, sin dependencias duras.
# =============================================================================

import logging
from typing import Optional, List, Dict, Any
import pyodbc

logger = logging.getLogger(__name__)


class InventarioRepository:
    """Repositorio de acceso a datos para Producto y Categoria en SQL Server."""

    def __init__(self, cursor: pyodbc.Cursor):
        self._cursor = cursor

    # -------------------------------------------------------------------------
    # CATEGORIAS
    # -------------------------------------------------------------------------

    def obtener_categorias(self) -> List[Dict[str, Any]]:
        """Retorna todas las categorías registradas."""
        sql = "SELECT id_categoria, nombre FROM Categoria ORDER BY nombre ASC"
        self._cursor.execute(sql)
        columns = [col[0] for col in self._cursor.description]
        return [dict(zip(columns, row)) for row in self._cursor.fetchall()]

    def obtener_categorias_con_conteo(self) -> List[Dict[str, Any]]:
        """Retorna todas las categorías junto con el número de productos asociados."""
        sql = """
            SELECT 
                c.id_categoria, 
                c.nombre, 
                COUNT(p.id_producto) AS total_productos
            FROM Categoria c
            LEFT JOIN Producto p ON c.id_categoria = p.id_categoria
            GROUP BY c.id_categoria, c.nombre
            ORDER BY c.nombre ASC
        """
        self._cursor.execute(sql)
        columns = [col[0] for col in self._cursor.description]
        return [dict(zip(columns, row)) for row in self._cursor.fetchall()]

    def obtener_categoria_por_id(self, id_categoria: int) -> Optional[Dict[str, Any]]:
        """Retorna una categoría por su ID."""
        sql = "SELECT id_categoria, nombre FROM Categoria WHERE id_categoria = ?"
        self._cursor.execute(sql, (id_categoria,))
        row = self._cursor.fetchone()
        if not row:
            return None
        columns = [col[0] for col in self._cursor.description]
        return dict(zip(columns, row))

    def existe_categoria_por_nombre(self, nombre: str, excluir_id: Optional[int] = None) -> bool:
        """Verifica si ya existe una categoría con el mismo nombre (insensible a mayúsculas/espacios)."""
        if excluir_id:
            sql = "SELECT COUNT(1) FROM Categoria WHERE LOWER(LTRIM(RTRIM(nombre))) = LOWER(?) AND id_categoria != ?"
            self._cursor.execute(sql, (nombre.strip(), excluir_id))
        else:
            sql = "SELECT COUNT(1) FROM Categoria WHERE LOWER(LTRIM(RTRIM(nombre))) = LOWER(?)"
            self._cursor.execute(sql, (nombre.strip(),))
        row = self._cursor.fetchone()
        return (row[0] if row else 0) > 0

    def crear_categoria(self, nombre: str) -> int:
        """Inserta una nueva categoría en SQL Server y retorna su id generado."""
        sql = "INSERT INTO Categoria (nombre) OUTPUT INSERTED.id_categoria VALUES (?)"
        self._cursor.execute(sql, (nombre.strip(),))
        row = self._cursor.fetchone()
        return row[0]

    def actualizar_categoria(self, id_categoria: int, nombre: str) -> bool:
        """Actualiza el nombre de una categoría existente."""
        sql = "UPDATE Categoria SET nombre = ? WHERE id_categoria = ?"
        self._cursor.execute(sql, (nombre.strip(), id_categoria))
        return self._cursor.rowcount > 0

    def contar_productos_por_categoria(self, id_categoria: int) -> int:
        """Retorna la cantidad de productos vinculados a una categoría."""
        sql = "SELECT COUNT(1) FROM Producto WHERE id_categoria = ?"
        self._cursor.execute(sql, (id_categoria,))
        row = self._cursor.fetchone()
        return row[0] if row else 0

    def eliminar_categoria(self, id_categoria: int) -> bool:
        """Elimina una categoría física de la tabla Categoria."""
        sql = "DELETE FROM Categoria WHERE id_categoria = ?"
        self._cursor.execute(sql, (id_categoria,))
        return self._cursor.rowcount > 0

    # -------------------------------------------------------------------------
    # PRODUCTOS (LECTURAS)
    # -------------------------------------------------------------------------

    def obtener_productos(
        self,
        id_categoria: Optional[int] = None,
        solo_activos: bool = True
    ) -> List[Dict[str, Any]]:
        """
        Retorna la lista de productos con datos de su categoría.
        Permite filtrar por categoría y estado de activación.
        """
        sql = """
            SELECT 
                p.id_producto,
                p.id_categoria,
                c.nombre AS categoria_nombre,
                p.codigo,
                p.nombre,
                p.descripcion,
                p.precio_venta,
                p.precio_costo,
                p.valor_garantia_envase,
                p.stock_bodega,
                p.estado
            FROM Producto p
            INNER JOIN Categoria c ON p.id_categoria = c.id_categoria
            WHERE 1=1
        """
        params = []

        if solo_activos:
            sql += " AND p.estado = 1"

        if id_categoria:
            sql += " AND p.id_categoria = ?"
            params.append(id_categoria)

        sql += " ORDER BY c.nombre ASC, p.nombre ASC"

        self._cursor.execute(sql, tuple(params))
        columns = [col[0] for col in self._cursor.description]
        return [dict(zip(columns, row)) for row in self._cursor.fetchall()]

    def obtener_producto_por_id(self, id_producto: int) -> Optional[Dict[str, Any]]:
        """Retorna un producto específico por su ID."""
        sql = """
            SELECT 
                p.id_producto,
                p.id_categoria,
                c.nombre AS categoria_nombre,
                p.codigo,
                p.nombre,
                p.descripcion,
                p.precio_venta,
                p.precio_costo,
                p.valor_garantia_envase,
                p.stock_bodega,
                p.estado
            FROM Producto p
            INNER JOIN Categoria c ON p.id_categoria = c.id_categoria
            WHERE p.id_producto = ?
        """
        self._cursor.execute(sql, (id_producto,))
        row = self._cursor.fetchone()
        if not row:
            return None
        columns = [col[0] for col in self._cursor.description]
        return dict(zip(columns, row))

    def obtener_producto_por_codigo(
        self,
        codigo: str,
        excluir_id: Optional[int] = None
    ) -> Optional[Dict[str, Any]]:
        """Verifica si ya existe un producto con el código especificado."""
        sql = "SELECT id_producto, codigo, nombre FROM Producto WHERE codigo = ?"
        params = [codigo.strip()]

        if excluir_id is not None:
            sql += " AND id_producto != ?"
            params.append(excluir_id)

        self._cursor.execute(sql, tuple(params))
        row = self._cursor.fetchone()
        if not row:
            return None
        columns = [col[0] for col in self._cursor.description]
        return dict(zip(columns, row))

    def obtener_stock_por_id(self, id_producto: int) -> Optional[int]:
        """Retorna el stock actual en bodega de un producto activo."""
        self._cursor.execute(
            "SELECT stock_bodega FROM Producto WHERE id_producto = ? AND estado = 1",
            (id_producto,),
        )
        row = self._cursor.fetchone()
        return row[0] if row else None

    def obtener_precio_por_id(self, id_producto: int) -> Optional[float]:
        """Retorna el precio de venta de un producto."""
        self._cursor.execute(
            "SELECT precio_venta FROM Producto WHERE id_producto = ? AND estado = 1",
            (id_producto,),
        )
        row = self._cursor.fetchone()
        return float(row[0]) if row else None

    def obtener_productos_con_stock_critico(self, umbral: int = 5) -> List[Dict[str, Any]]:
        """Retorna productos con stock inferior o igual al umbral (para dashboard/alertas)."""
        sql = """
            SELECT 
                p.id_producto,
                p.nombre,
                p.stock_bodega,
                c.nombre AS categoria
            FROM Producto p
            INNER JOIN Categoria c ON p.id_categoria = c.id_categoria
            WHERE p.stock_bodega <= ? AND p.estado = 1
            ORDER BY p.stock_bodega ASC
        """
        self._cursor.execute(sql, (umbral,))
        columns = [col[0] for col in self._cursor.description]
        return [dict(zip(columns, row)) for row in self._cursor.fetchall()]

    def tiene_movimientos_asociados(self, id_producto: int) -> bool:
        """Verifica si el producto tiene detalles de movimientos o kardex registrados."""
        sql = """
            SELECT COUNT(1) FROM (
                SELECT id_producto FROM Detalle_Movimiento WHERE id_producto = ?
                UNION ALL
                SELECT id_producto FROM Kardex WHERE id_producto = ?
            ) AS t
        """
        self._cursor.execute(sql, (id_producto, id_producto))
        row = self._cursor.fetchone()
        return (row[0] if row else 0) > 0

    # -------------------------------------------------------------------------
    # PRODUCTOS (ESCRITURAS)
    # -------------------------------------------------------------------------

    def crear_producto(self, datos: Dict[str, Any]) -> int:
        """Inserta un nuevo producto en SQL Server y retorna su id generado."""
        sql = """
            INSERT INTO Producto (
                id_categoria, codigo, nombre, descripcion,
                precio_venta, precio_costo, valor_garantia_envase,
                stock_bodega, estado
            )
            OUTPUT INSERTED.id_producto
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
        """
        self._cursor.execute(
            sql,
            (
                datos['id_categoria'],
                datos['codigo'].strip(),
                datos['nombre'].strip(),
                datos.get('descripcion'),
                float(datos.get('precio_venta', 0.0)),
                float(datos.get('precio_costo', 0.0)),
                float(datos.get('valor_garantia_envase', 0.0)),
                int(datos.get('stock_bodega', 0)),
                1 if datos.get('estado', True) else 0,
            ),
        )
        nuevo_id = self._cursor.fetchone()[0]
        logger.info(f"Producto creado exitosamente con ID #{nuevo_id} (Código: {datos['codigo']}).")
        return nuevo_id

    def actualizar_producto(self, id_producto: int, datos: Dict[str, Any]) -> bool:
        """Actualiza los datos de un producto existente."""
        sql = """
            UPDATE Producto
            SET id_categoria = ?,
                codigo = ?,
                nombre = ?,
                descripcion = ?,
                precio_venta = ?,
                precio_costo = ?,
                valor_garantia_envase = ?,
                stock_bodega = ?,
                estado = ?
            WHERE id_producto = ?
        """
        self._cursor.execute(
            sql,
            (
                datos['id_categoria'],
                datos['codigo'].strip(),
                datos['nombre'].strip(),
                datos.get('descripcion'),
                float(datos.get('precio_venta', 0.0)),
                float(datos.get('precio_costo', 0.0)),
                float(datos.get('valor_garantia_envase', 0.0)),
                int(datos.get('stock_bodega', 0)),
                1 if datos.get('estado', True) else 0,
                id_producto,
            ),
        )
        afectados = self._cursor.rowcount
        logger.info(f"Producto #{id_producto} actualizado ({afectados} filas afectadas).")
        return afectados > 0

    def eliminar_producto(self, id_producto: int) -> bool:
        """Realiza borrado lógico cambiando estado a 0."""
        sql = "UPDATE Producto SET estado = 0 WHERE id_producto = ?"
        self._cursor.execute(sql, (id_producto,))
        afectados = self._cursor.rowcount
        logger.info(f"Producto #{id_producto} desactivado (borrado lógico).")
        return afectados > 0

    def actualizar_stock(self, id_producto: int, cantidad: int, tipo_movimiento: str) -> None:
        """
        Actualiza el stock_bodega según el tipo de movimiento:
        - 'ENTRADA' o 'RECOLECCION': incrementa stock
        - 'SALIDA' o 'VENTA': decrementa stock con validación de no negativos
        """
        if tipo_movimiento.upper() in ('ENTRADA', 'RECOLECCION', 'INCREMENTO'):
            self.incrementar_stock(id_producto, cantidad)
        elif tipo_movimiento.upper() in ('SALIDA', 'VENTA', 'DESCUENTO'):
            self.descontar_stock(id_producto, cantidad)
        else:
            raise ValueError(f"Tipo de movimiento de stock no reconocido: {tipo_movimiento}")

    def descontar_stock(self, id_producto: int, cantidad: int) -> None:
        """Descuenta stock garantizando integridad en BD."""
        sql = """
            UPDATE Producto
            SET stock_bodega = stock_bodega - ?
            WHERE id_producto = ?
              AND stock_bodega >= ?
        """
        self._cursor.execute(sql, (cantidad, id_producto, cantidad))
        if self._cursor.rowcount == 0:
            raise ValueError(
                f"Stock insuficiente para el producto #{id_producto}. "
                f"No se puede descontar {cantidad} unidades."
            )
        logger.info(f"Stock producto #{id_producto} reducido en {cantidad}.")

    def incrementar_stock(self, id_producto: int, cantidad: int) -> None:
        """Incrementa el stock de bodega."""
        sql = "UPDATE Producto SET stock_bodega = stock_bodega + ? WHERE id_producto = ?"
        self._cursor.execute(sql, (cantidad, id_producto))
        logger.info(f"Stock producto #{id_producto} incrementado en {cantidad}.")
