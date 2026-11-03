# =============================================================================
# app/models/usuario.py - Modelo de Dominio: Usuario
#
# PRINCIPIO S (SRP): Clase de datos pura que representa la entidad Usuario
#   de la tabla SQL Server. No contiene lógica de negocio ni acceso a BD.
# =============================================================================

from dataclasses import dataclass, field
from typing import Optional


@dataclass
class Rol:
    """Representa la tabla `Rol` de la base de datos."""
    id_rol: int
    nombre: str          # 'Admin', 'Vendedor', etc.
    descripcion: str = ''

    def __str__(self) -> str:
        return self.nombre


@dataclass
class Usuario:
    """
    Representa la tabla `Usuario` de la base de datos.

    Este modelo es un DTO (Data Transfer Object) puro — solo transporta
    datos entre capas. No abre conexiones ni ejecuta SQL.

    Compatible con Flask-Session: los datos del usuario se guardan en
    flask.session como diccionario usando el método `to_dict()`.
    """
    id_usuario: int
    nombre_usuario: str       # Username de login
    nombre_completo: str      # Nombre para mostrar en la UI
    password_hash: str        # Hash bcrypt/pbkdf2 almacenado en BD
    id_rol: int               # FK a tabla Rol
    nombre_rol: str = ''      # JOIN con tabla Rol (se llena en el repositorio)
    activo: bool = True
    email: Optional[str] = None

    # --- Helpers para verificación de roles ---
    @property
    def es_admin(self) -> bool:
        return self.nombre_rol.lower() == 'admin'

    @property
    def es_vendedor(self) -> bool:
        return self.nombre_rol.lower() == 'vendedor'

    def tiene_rol(self, *roles: str) -> bool:
        """Verifica si el usuario tiene alguno de los roles indicados."""
        return self.nombre_rol.lower() in [r.lower() for r in roles]

    def to_dict(self) -> dict:
        """
        Serializa el usuario a dict para almacenar en flask.session.
        NO incluye el password_hash por seguridad.
        """
        return {
            'id_usuario': self.id_usuario,
            'nombre_usuario': self.nombre_usuario,
            'nombre_completo': self.nombre_completo,
            'id_rol': self.id_rol,
            'nombre_rol': self.nombre_rol,
            'activo': self.activo,
            'email': self.email,
        }

    @classmethod
    def from_dict(cls, data: dict) -> 'Usuario':
        """
        Reconstruye un Usuario desde un dict de flask.session.
        Útil en los decoradores para obtener el usuario actual.
        """
        return cls(
            id_usuario=data['id_usuario'],
            nombre_usuario=data['nombre_usuario'],
            nombre_completo=data['nombre_completo'],
            password_hash='',   # No se guarda en sesión
            id_rol=data['id_rol'],
            nombre_rol=data.get('nombre_rol', ''),
            activo=data.get('activo', True),
            email=data.get('email'),
        )

    def __repr__(self) -> str:
        return f"<Usuario id={self.id_usuario} username='{self.nombre_usuario}' rol='{self.nombre_rol}'>"
