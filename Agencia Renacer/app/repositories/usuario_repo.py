# =============================================================================
# app/repositories/usuario_repo.py - Repositorio de Usuarios
#
# PRINCIPIO S (SRP): Solo ejecuta SQL contra las tablas Usuario y Rol.
#                    Sin lógica de negocio, sin hashing, sin sesiones.
# PRINCIPIO D (DIP): Recibe el cursor como dependencia inyectada.
# =============================================================================

import logging
from typing import Optional
import pyodbc

from app.models.usuario import Usuario

logger = logging.getLogger(__name__)


class UsuarioRepository:
    """Repositorio de acceso a datos para la tabla Usuario."""

    def __init__(self, cursor: pyodbc.Cursor):
        self._cursor = cursor

    # ------------------------------------------------------------------
    # LECTURA
    # ------------------------------------------------------------------

    def obtener_por_username(self, username: str) -> Optional[Usuario]:
        """
        Busca un usuario activo por su nombre de usuario (login).
        Hace JOIN con Rol para obtener el nombre del rol en un solo query.

        Args:
            username: Nombre de usuario ingresado en el formulario.

        Returns:
            Usuario o None si no existe o está inactivo.
        """
        sql = """
            SELECT
                u.id_usuario,
                u.nombre_usuario,
                u.nombre_completo,
                u.password_hash,
                u.id_rol,
                r.nombre_rol,
                u.estado
            FROM Usuario u
            INNER JOIN Rol r ON u.id_rol = r.id_rol
            WHERE u.nombre_usuario = ?
              AND u.estado = 1
        """
        self._cursor.execute(sql, (username,))
        row = self._cursor.fetchone()

        if not row:
            logger.debug(f"Usuario '{username}' no encontrado o inactivo.")
            return None

        return Usuario(
            id_usuario=row.id_usuario,
            nombre_usuario=row.nombre_usuario,
            nombre_completo=row.nombre_completo,
            password_hash=row.password_hash,
            id_rol=row.id_rol,
            nombre_rol=row.nombre_rol,
            activo=bool(row.estado),
        )

    def obtener_por_id(self, id_usuario: int) -> Optional[Usuario]:
        """Obtiene un usuario por su ID primario."""
        sql = """
            SELECT u.id_usuario, u.nombre_usuario, u.nombre_completo,
                   u.password_hash, u.id_rol, r.nombre_rol,
                   u.estado
            FROM Usuario u
            INNER JOIN Rol r ON u.id_rol = r.id_rol
            WHERE u.id_usuario = ?
        """
        self._cursor.execute(sql, (id_usuario,))
        row = self._cursor.fetchone()
        if not row:
            return None
        return Usuario(
            id_usuario=row.id_usuario,
            nombre_usuario=row.nombre_usuario,
            nombre_completo=row.nombre_completo,
            password_hash=row.password_hash,
            id_rol=row.id_rol,
            nombre_rol=row.nombre_rol,
            activo=bool(row.estado),
        )

    def obtener_por_id_con_fecha(self, id_usuario: int) -> Optional[dict]:
        """
        Obtiene un usuario por su ID incluyendo fecha_creacion y nombre del rol.
        Retorna un dict listo para usar en la vista de perfil.

        Args:
            id_usuario: PK del usuario.

        Returns:
            dict con todos los datos del perfil o None si no existe.
        """
        sql = """
            SELECT
                u.id_usuario,
                u.nombre_usuario,
                u.nombre_completo,
                u.password_hash,
                u.id_rol,
                r.nombre_rol,
                u.estado,
                u.fecha_creacion
            FROM Usuario u
            INNER JOIN Rol r ON u.id_rol = r.id_rol
            WHERE u.id_usuario = ?
        """
        self._cursor.execute(sql, (id_usuario,))
        row = self._cursor.fetchone()
        if not row:
            return None

        columns = [col[0] for col in self._cursor.description]
        return dict(zip(columns, row))

    def obtener_todos(self) -> list[Usuario]:
        """Retorna todos los usuarios con su rol (para gestión de usuarios)."""
        sql = """
            SELECT u.id_usuario, u.nombre_usuario, u.nombre_completo,
                   u.password_hash, u.id_rol, r.nombre_rol,
                   u.estado
            FROM Usuario u
            INNER JOIN Rol r ON u.id_rol = r.id_rol
            ORDER BY u.nombre_completo
        """
        self._cursor.execute(sql)
        usuarios = []
        for row in self._cursor.fetchall():
            usuarios.append(Usuario(
                id_usuario=row.id_usuario,
                nombre_usuario=row.nombre_usuario,
                nombre_completo=row.nombre_completo,
                password_hash=row.password_hash,
                id_rol=row.id_rol,
                nombre_rol=row.nombre_rol,
                activo=bool(row.estado),
            ))
        return usuarios

    def username_existe(self, username: str, excluir_id: int = None) -> bool:
        """
        Verifica si un nombre de usuario ya está registrado.

        Args:
            username: Nombre de usuario a verificar.
            excluir_id: ID de usuario a excluir de la búsqueda (útil al editar).
        """
        sql = "SELECT 1 FROM Usuario WHERE nombre_usuario = ?"
        params = [username]
        if excluir_id is not None:
            sql += " AND id_usuario != ?"
            params.append(excluir_id)
        self._cursor.execute(sql, tuple(params))
        return self._cursor.fetchone() is not None

    # ------------------------------------------------------------------
    # ESCRITURA
    # ------------------------------------------------------------------

    def crear(
        self,
        nombre_usuario: str,
        nombre_completo: str,
        password_hash: str,
        id_rol: int,
        email: str = None,
    ) -> int:
        """
        Inserta un nuevo usuario en la base de datos.

        Args:
            password_hash: Hash PBKDF2 generado por auth_service (NO texto plano).

        Returns:
            int: ID del usuario recién creado.
        """
        sql = """
            INSERT INTO Usuario
                (nombre_usuario, nombre_completo, password_hash,
                 id_rol, estado)
            OUTPUT INSERTED.id_usuario
            VALUES (?, ?, ?, ?, 1)
        """
        self._cursor.execute(sql, (
            nombre_usuario, nombre_completo, password_hash, id_rol
        ))
        id_nuevo = self._cursor.fetchone()[0]
        logger.info(f"Usuario '{nombre_usuario}' creado (ID: {id_nuevo}).")
        return id_nuevo

    def actualizar_password(self, id_usuario: int, nuevo_hash: str) -> None:
        """Actualiza el hash de contraseña de un usuario."""
        self._cursor.execute(
            "UPDATE Usuario SET password_hash = ? WHERE id_usuario = ?",
            (nuevo_hash, id_usuario)
        )
        logger.info(f"Password actualizado para usuario ID {id_usuario}.")

    def actualizar_datos_basicos(
        self,
        id_usuario: int,
        nombre_completo: str,
        nombre_usuario: str,
    ) -> bool:
        """
        Actualiza SOLO nombre_completo y nombre_usuario del propio perfil.
        No toca id_rol, estado ni password_hash (seguridad: auto-edición).

        Args:
            id_usuario:      PK del usuario que se edita (debe ser el de sesión).
            nombre_completo: Nuevo nombre completo.
            nombre_usuario:  Nuevo username de login.

        Returns:
            True si se actualizó al menos una fila.
        """
        sql = """
            UPDATE Usuario
            SET nombre_completo = ?,
                nombre_usuario  = ?
            WHERE id_usuario = ?
        """
        self._cursor.execute(sql, (nombre_completo, nombre_usuario, id_usuario))
        afectados = self._cursor.rowcount
        logger.info(
            f"Perfil básico actualizado para usuario ID {id_usuario} ({afectados} filas)."
        )
        return afectados > 0


    def actualizar_usuario(
        self,
        id_usuario: int,
        nombre_completo: str,
        id_rol: int,
        estado: int,
    ) -> bool:
        """
        Actualiza nombre completo, rol y estado de un usuario existente.
        NO modifica el nombre_usuario ni el password_hash.

        Returns:
            True si se actualizó al menos una fila.
        """
        sql = """
            UPDATE Usuario
            SET nombre_completo = ?,
                id_rol          = ?,
                estado          = ?
            WHERE id_usuario = ?
        """
        self._cursor.execute(sql, (nombre_completo, id_rol, estado, id_usuario))
        afectados = self._cursor.rowcount
        logger.info(f"Usuario ID {id_usuario} actualizado ({afectados} filas).")
        return afectados > 0

    def desactivar_usuario(self, id_usuario: int) -> bool:
        """Aplica borrado lógico cambiando estado a 0 (Inactivo)."""
        self._cursor.execute(
            "UPDATE Usuario SET estado = 0 WHERE id_usuario = ?",
            (id_usuario,)
        )
        afectados = self._cursor.rowcount
        logger.info(f"Usuario ID {id_usuario} desactivado (estado=0).")
        return afectados > 0

    def contar_admins_activos(self) -> int:
        """
        Retorna el número de usuarios con rol Admin y estado activo.
        Usado para validar que siempre quede al menos un admin operativo.
        """
        sql = """
            SELECT COUNT(1)
            FROM Usuario u
            INNER JOIN Rol r ON u.id_rol = r.id_rol
            WHERE r.nombre_rol = 'Admin'
              AND u.estado = 1
        """
        self._cursor.execute(sql)
        row = self._cursor.fetchone()
        return row[0] if row else 0

    def obtener_roles(self) -> list:
        """
        Retorna todos los roles disponibles para el select en el formulario.

        Returns:
            Lista de dicts con {id_rol, nombre_rol, descripcion}.
        """
        self._cursor.execute(
            "SELECT id_rol, nombre_rol, descripcion FROM Rol ORDER BY nombre_rol"
        )
        columns = [col[0] for col in self._cursor.description]
        return [dict(zip(columns, row)) for row in self._cursor.fetchall()]

