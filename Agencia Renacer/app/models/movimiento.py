# =============================================================================
# app/models/movimiento.py - Modelos de Dominio: Movimiento, Detalle, Kardex y Vehículo
#
# PRINCIPIO S (SRP): DTOs puros que representan las entidades transaccionales.
# =============================================================================

from dataclasses import dataclass, field
from datetime import datetime
from typing import Optional, List


@dataclass
class Vehiculo:
    """Representa la tabla `Vehiculo` en SQL Server."""
    id_vehiculo: Optional[int] = None
    placa: str = ''
    marca: str = ''
    modelo: str = ''
    capacidad_cajas: int = 0
    estado: str = 'DISPONIBLE'

    def to_dict(self) -> dict:
        return {
            'id_vehiculo': self.id_vehiculo,
            'placa': self.placa,
            'marca': self.marca,
            'modelo': self.modelo,
            'capacidad_cajas': self.capacidad_cajas,
            'estado': self.estado
        }


@dataclass
class DetalleMovimiento:
    """Representa un ítem en la tabla `Detalle_Movimiento`."""
    id_detalle: Optional[int] = None
    id_movimiento: Optional[int] = None
    id_producto: int = 0
    cantidad: int = 0
    tipo_operacion: str = 'ENTREGA'  # 'ENTREGA' (sale de bodega) o 'RECOLECCION' (entra a bodega)
    precio_unitario: float = 0.0
    subtotal: float = 0.0
    producto_nombre: str = ''
    producto_codigo: str = ''
    es_retornable: bool = False

    def to_dict(self) -> dict:
        return {
            'id_detalle': self.id_detalle,
            'id_movimiento': self.id_movimiento,
            'id_producto': self.id_producto,
            'cantidad': self.cantidad,
            'tipo_operacion': self.tipo_operacion,
            'precio_unitario': float(self.precio_unitario),
            'subtotal': float(self.subtotal),
            'producto_nombre': self.producto_nombre,
            'producto_codigo': self.producto_codigo,
            'es_retornable': self.es_retornable
        }


@dataclass
class Kardex:
    """Representa un registro de auditoría en la tabla `Kardex`."""
    id_kardex: Optional[int] = None
    fecha_hora: Optional[datetime] = None
    id_producto: int = 0
    tipo_movimiento: str = 'SALIDA'  # 'ENTRADA', 'SALIDA', 'AJUSTE'
    cantidad: int = 0
    stock_resultante: int = 0
    id_movimiento_referencia: Optional[int] = None
    id_usuario: Optional[int] = None
    motivo: Optional[str] = None

    def to_dict(self) -> dict:
        return {
            'id_kardex': self.id_kardex,
            'fecha_hora': self.fecha_hora.strftime('%Y-%m-%d %H:%M:%S') if self.fecha_hora else None,
            'id_producto': self.id_producto,
            'tipo_movimiento': self.tipo_movimiento,
            'cantidad': self.cantidad,
            'stock_resultante': self.stock_resultante,
            'id_movimiento_referencia': self.id_movimiento_referencia,
            'id_usuario': self.id_usuario,
            'motivo': self.motivo
        }


@dataclass
class Movimiento:
    """Representa la cabecera de la transacción en la tabla `Movimiento`."""
    id_movimiento: Optional[int] = None
    fecha_hora: Optional[datetime] = None
    id_cliente: int = 0
    id_usuario: int = 0
    id_vehiculo: Optional[int] = None
    tipo_movimiento: str = 'VENTA'  # 'VENTA', 'RECOLECCION', 'AJUSTE'
    estado: str = 'COMPLETADO'
    observacion: Optional[str] = None
    detalles: List[DetalleMovimiento] = field(default_factory=list)

    # Campos enriquecidos para vistas
    cliente_nombre: str = ''
    cliente_ruc: str = ''
    usuario_nombre: str = ''
    vehiculo_placa: str = ''
    numero_factura: Optional[str] = None
    total_factura: Optional[float] = None
    metodo_pago: Optional[str] = None

    def to_dict(self) -> dict:
        return {
            'id_movimiento': self.id_movimiento,
            'fecha_hora': self.fecha_hora.strftime('%Y-%m-%d %H:%M:%S') if self.fecha_hora else None,
            'id_cliente': self.id_cliente,
            'id_usuario': self.id_usuario,
            'id_vehiculo': self.id_vehiculo,
            'tipo_movimiento': self.tipo_movimiento,
            'estado': self.estado,
            'observacion': self.observacion,
            'cliente_nombre': self.cliente_nombre,
            'cliente_ruc': self.cliente_ruc,
            'usuario_nombre': self.usuario_nombre,
            'vehiculo_placa': self.vehiculo_placa,
            'numero_factura': self.numero_factura,
            'total_factura': float(self.total_factura) if self.total_factura is not None else None,
            'metodo_pago': self.metodo_pago,
            'detalles': [d.to_dict() for d in self.detalles]
        }
