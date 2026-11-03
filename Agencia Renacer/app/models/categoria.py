# =============================================================================
# app/models/categoria.py - Modelo de Dominio: Categoria
#
# PRINCIPIO S (SRP): DTO puro que representa la entidad Categoria.
# =============================================================================

from dataclasses import dataclass
from typing import Optional


@dataclass
class Categoria:
    """Representa un registro de la tabla Categoria en SQL Server."""
    id_categoria: Optional[int] = None
    nombre: str = ''

    def to_dict(self) -> dict:
        return {
            'id_categoria': self.id_categoria,
            'nombre': self.nombre
        }

    @classmethod
    def from_dict(cls, data: dict) -> 'Categoria':
        return cls(
            id_categoria=data.get('id_categoria'),
            nombre=data.get('nombre', '')
        )
