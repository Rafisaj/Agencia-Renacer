# =============================================================================
# app/models/cliente.py - Modelo de Dominio: Cliente
#
# PRINCIPIO S (SRP): DTO puro que representa la entidad Cliente.
# =============================================================================

from dataclasses import dataclass
from datetime import datetime
from typing import Optional


@dataclass
class Cliente:
    """Representa un registro de la tabla Cliente en SQL Server."""
    id_cliente: Optional[int] = None
    nombre_comercial: str = ''
    nombre_contacto: Optional[str] = None
    ruc_cedula: str = ''
    telefono: Optional[str] = None
    direccion: Optional[str] = None
    saldo_dinero: float = 0.0
    saldo_envases: int = 0
    limite_credito_dinero: float = 0.0
    limite_credito_envases: int = 0
    estado: bool = True
    fecha_registro: Optional[datetime] = None

    @property
    def tiene_deuda_envases(self) -> bool:
        return self.saldo_envases > 0

    @property
    def tiene_deuda_dinero(self) -> bool:
        return self.saldo_dinero > 0

    @property
    def excede_limite_envases(self) -> bool:
        if self.limite_credito_envases > 0:
            return self.saldo_envases > self.limite_credito_envases
        return False

    @property
    def excede_limite_dinero(self) -> bool:
        if self.limite_credito_dinero > 0:
            return self.saldo_dinero > self.limite_credito_dinero
        return False

    def to_dict(self) -> dict:
        return {
            'id_cliente': self.id_cliente,
            'nombre_comercial': self.nombre_comercial,
            'nombre_contacto': self.nombre_contacto,
            'ruc_cedula': self.ruc_cedula,
            'telefono': self.telefono,
            'direccion': self.direccion,
            'saldo_dinero': float(self.saldo_dinero),
            'saldo_envases': int(self.saldo_envases),
            'limite_credito_dinero': float(self.limite_credito_dinero),
            'limite_credito_envases': int(self.limite_credito_envases),
            'estado': bool(self.estado),
            'fecha_registro': self.fecha_registro.strftime('%Y-%m-%d %H:%M') if self.fecha_registro else None,
            'tiene_deuda_envases': self.tiene_deuda_envases,
            'tiene_deuda_dinero': self.tiene_deuda_dinero,
            'excede_limite_envases': self.excede_limite_envases,
            'excede_limite_dinero': self.excede_limite_dinero
        }

    @classmethod
    def from_dict(cls, data: dict) -> 'Cliente':
        return cls(
            id_cliente=data.get('id_cliente'),
            nombre_comercial=str(data.get('nombre_comercial', '')).strip(),
            nombre_contacto=data.get('nombre_contacto'),
            ruc_cedula=str(data.get('ruc_cedula', '')).strip(),
            telefono=data.get('telefono'),
            direccion=data.get('direccion'),
            saldo_dinero=float(data.get('saldo_dinero', 0.0)),
            saldo_envases=int(data.get('saldo_envases', 0)),
            limite_credito_dinero=float(data.get('limite_credito_dinero', 0.0)),
            limite_credito_envases=int(data.get('limite_credito_envases', 0)),
            estado=bool(data.get('estado', True)),
            fecha_registro=data.get('fecha_registro')
        )
