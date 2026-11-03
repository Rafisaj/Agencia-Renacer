# =============================================================================
# app/models/vehiculo.py - Modelo de Dominio: Vehiculo
#
# PRINCIPIO S (SRP): DTO puro que representa la entidad Vehiculo.
# =============================================================================

from dataclasses import dataclass
from typing import Optional


@dataclass
class Vehiculo:
    """Representa un registro de la tabla Vehiculo en SQL Server."""
    id_vehiculo: Optional[int] = None
    placa: str = ''
    marca: str = ''
    modelo: str = ''
    capacidad_cajas: int = 0
    estado: str = 'DISPONIBLE'
    total_rutas: int = 0
    total_ventas: int = 0

    ESTADOS_VALIDOS = ('DISPONIBLE', 'EN_RUTA', 'MANTENIMIENTO', 'INACTIVO')

    @property
    def esta_disponible(self) -> bool:
        return (self.estado or '').upper() == 'DISPONIBLE'

    @property
    def badge_color(self) -> str:
        colores = {
            'DISPONIBLE': 'success',
            'ACTIVO': 'success',
            'EN_RUTA': 'primary',
            'MANTENIMIENTO': 'warning text-dark',
            'INACTIVO': 'secondary'
        }
        return colores.get((self.estado or '').upper(), 'secondary')

    def to_dict(self) -> dict:
        return {
            'id_vehiculo': self.id_vehiculo,
            'placa': self.placa,
            'marca': self.marca,
            'modelo': self.modelo,
            'capacidad_cajas': int(self.capacidad_cajas or 0),
            'estado': (self.estado or 'DISPONIBLE').upper(),
            'esta_disponible': self.esta_disponible,
            'badge_color': self.badge_color,
            'total_rutas': int(self.total_rutas or 0),
            'total_ventas': int(self.total_ventas or 0),
        }

    @classmethod
    def from_row(cls, row: dict) -> 'Vehiculo':
        return cls(
            id_vehiculo=row.get('id_vehiculo'),
            placa=row.get('placa', '') or '',
            marca=row.get('marca', '') or '',
            modelo=row.get('modelo', '') or '',
            capacidad_cajas=int(row.get('capacidad_cajas') or 0),
            estado=str(row.get('estado') or 'DISPONIBLE').upper(),
            total_rutas=int(row.get('total_rutas') or 0),
            total_ventas=int(row.get('total_ventas') or 0),
        )
