# =============================================================================
# app/models/factura.py - Modelo de Dominio: Factura Fiscal y Configuración Empresa
#
# PRINCIPIO S (SRP): DTO puro que representa los comprobantes fiscales y datos de emisor.
# =============================================================================

from dataclasses import dataclass
from datetime import datetime, date
from typing import Optional, List


@dataclass
class ConfiguracionEmpresa:
    """Representa la tabla `Configuracion_Empresa` para facturación DGI."""
    id_config: Optional[int] = None
    razon_social: str = 'Agencia Renacer, S.A.'
    nombre_comercial: str = 'Agencia Renacer'
    ruc: str = 'J0310000000001'
    direccion_matriz: str = 'Managua, Nicaragua - Reparto Central, Módulo 4'
    telefono: str = '+505 2222-0000'
    email: str = 'facturacion@agenciarenacer.com'
    actividad_economica: str = 'Distribución de Bebidas y Gestión de Envases Retornables'
    logo_path: Optional[str] = None
    serie_factura: str = 'B-001'
    correlativo_actual: int = 0
    fecha_inicio_actividades: Optional[date] = None

    def to_dict(self) -> dict:
        return {
            'id_config': self.id_config,
            'razon_social': self.razon_social,
            'nombre_comercial': self.nombre_comercial,
            'ruc': self.ruc,
            'direccion_matriz': self.direccion_matriz,
            'telefono': self.telefono,
            'email': self.email,
            'actividad_economica': self.actividad_economica,
            'logo_path': self.logo_path,
            'serie_factura': self.serie_factura,
            'correlativo_actual': self.correlativo_actual
        }


@dataclass
class Factura:
    """Representa un registro de la tabla `Factura` en SQL Server."""
    id_factura: Optional[int] = None
    id_movimiento: int = 0
    numero_factura: str = ''
    fecha_emision: Optional[datetime] = None
    subtotal: float = 0.0
    iva_porcentaje: float = 15.00
    iva_monto: float = 0.0
    total: float = 0.0
    metodo_pago: str = 'Efectivo'
    estado: str = 'EMITIDA'  # 'EMITIDA', 'ANULADA'
    observaciones: Optional[str] = None

    # Datos adicionales provenientes de JOINs
    cliente_nombre: str = ''
    cliente_ruc: str = ''
    cliente_direccion: str = ''
    cliente_telefono: str = ''
    usuario_nombre: str = ''

    @property
    def esta_anulada(self) -> bool:
        return self.estado.upper() == 'ANULADA'

    def to_dict(self) -> dict:
        return {
            'id_factura': self.id_factura,
            'id_movimiento': self.id_movimiento,
            'numero_factura': self.numero_factura,
            'fecha_emision': self.fecha_emision.strftime('%Y-%m-%d %H:%M:%S') if self.fecha_emision else None,
            'subtotal': float(self.subtotal),
            'iva_porcentaje': float(self.iva_porcentaje),
            'iva_monto': float(self.iva_monto),
            'total': float(self.total),
            'metodo_pago': self.metodo_pago,
            'estado': self.estado,
            'observaciones': self.observaciones,
            'cliente_nombre': self.cliente_nombre,
            'cliente_ruc': self.cliente_ruc,
            'cliente_direccion': self.cliente_direccion,
            'cliente_telefono': self.cliente_telefono,
            'usuario_nombre': self.usuario_nombre,
            'esta_anulada': self.esta_anulada
        }
