# =============================================================================
# app/models/producto.py - Modelo de Dominio: Producto
#
# PRINCIPIO S (SRP): DTO puro que representa la entidad Producto.
# =============================================================================

from dataclasses import dataclass
from typing import Optional


@dataclass
class Producto:
    """Representa un registro de la tabla Producto en SQL Server."""
    id_producto: Optional[int] = None
    id_categoria: int = 1
    codigo: str = ''
    nombre: str = ''
    descripcion: Optional[str] = None
    precio_venta: float = 0.0
    precio_costo: float = 0.0
    valor_garantia_envase: float = 0.0
    stock_bodega: int = 0
    estado: bool = True
    categoria_nombre: str = ''  # Para visualización proveniente de JOIN

    @property
    def es_retornable(self) -> bool:
        """Indica si el producto requiere control de envase retornable."""
        return (
            self.valor_garantia_envase > 0
            or 'retornable' in self.categoria_nombre.lower()
            or 'envase' in self.categoria_nombre.lower()
        )

    def to_dict(self) -> dict:
        return {
            'id_producto': self.id_producto,
            'id_categoria': self.id_categoria,
            'codigo': self.codigo,
            'nombre': self.nombre,
            'descripcion': self.descripcion,
            'precio_venta': float(self.precio_venta),
            'precio_costo': float(self.precio_costo),
            'valor_garantia_envase': float(self.valor_garantia_envase),
            'stock_bodega': int(self.stock_bodega),
            'estado': bool(self.estado),
            'categoria_nombre': self.categoria_nombre,
            'es_retornable': self.es_retornable
        }

    @classmethod
    def from_dict(cls, data: dict) -> 'Producto':
        return cls(
            id_producto=data.get('id_producto'),
            id_categoria=int(data.get('id_categoria', 1)),
            codigo=str(data.get('codigo', '')).strip(),
            nombre=str(data.get('nombre', '')).strip(),
            descripcion=data.get('descripcion'),
            precio_venta=float(data.get('precio_venta', 0.0)),
            precio_costo=float(data.get('precio_costo', 0.0)),
            valor_garantia_envase=float(data.get('valor_garantia_envase', 0.0)),
            stock_bodega=int(data.get('stock_bodega', 0)),
            estado=bool(data.get('estado', True)),
            categoria_nombre=data.get('categoria_nombre', '')
        )
