# =============================================================================
# app/models/configuracion.py - Modelo de Dominio: Configuración de Empresa
#
# PRINCIPIO S (SRP): Clase de datos pura que representa la entidad
#   Configuracion_Empresa de la tabla SQL Server.
#   Sin lógica de negocio, sin acceso a BD.
# =============================================================================

from dataclasses import dataclass, field
from typing import Optional
from datetime import date


@dataclass
class ConfiguracionEmpresa:
    """
    Representa la tabla `Configuracion_Empresa` de la base de datos.
    Almacena los datos fiscales, de contacto y de facturación de la empresa.
    """
    id_config: int
    razon_social: str
    nombre_comercial: str
    ruc: str
    direccion_matriz: str = ''
    telefono: str = ''
    email: str = ''
    actividad_economica: str = ''
    logo_path: Optional[str] = None
    serie_factura: str = 'B-001'
    correlativo_actual: int = 1
    fecha_inicio_actividades: Optional[date] = None

    def to_dict(self) -> dict:
        """Serializa a dict para uso en templates Jinja2."""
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
            'correlativo_actual': self.correlativo_actual,
            'fecha_inicio_actividades': (
                self.fecha_inicio_actividades.isoformat()
                if self.fecha_inicio_actividades else None
            ),
        }

    def __repr__(self) -> str:
        return f"<ConfiguracionEmpresa ruc='{self.ruc}' razon_social='{self.razon_social}'>"
