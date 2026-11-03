# =============================================================================
# app/services/perfil_service.py - Servicio de Gestión de Perfil Propio
#
# PRINCIPIO S (SRP): Solo contiene lógica de negocio para que un usuario
#   pueda gestionar su PROPIO perfil.
#   - NO permite cambiar rol ni estado (eso es responsabilidad de AdminService).
#   - NO maneja sesiones (eso es responsabilidad de perfil_routes.py).
#   - NO ejecuta SQL directamente (eso es responsabilidad de UsuarioRepository).
#
# PRINCIPIO D (DIP): Recibe el cursor de BD inyectado en el constructor.
# =============================================================================

import logging
from typing import Optional

import pyodbc
from werkzeug.security import check_password_hash, generate_password_hash

from app.repositories.usuario_repo import UsuarioRepository

logger = logging.getLogger(__name__)


class PerfilService:
    """
    Servicio de lógica de negocio para la gestión del perfil del usuario logueado.

    Principio D (DIP): El cursor pyodbc se inyecta en el constructor.
    La ruta abre la conexión y pasa el cursor; este servicio no sabe
    cómo se conecta a la base de datos.
    """

    def __init__(self, cursor: pyodbc.Cursor):
        self._repo = UsuarioRepository(cursor)

    # ------------------------------------------------------------------
    # LECTURA
    # ------------------------------------------------------------------

    def obtener_perfil(self, id_usuario: int) -> dict:
        """
        Obtiene todos los datos del perfil del usuario incluyendo su rol
        y fecha de creación de la cuenta.

        Args:
            id_usuario: ID del usuario logueado (desde flask.session).

        Returns:
            dict con los datos del perfil.

        Raises:
            ValueError: Si el usuario no existe en la BD.
        """
        perfil = self._repo.obtener_por_id_con_fecha(id_usuario)
        if not perfil:
            raise ValueError(f"Usuario con ID {id_usuario} no encontrado.")
        return perfil

    # ------------------------------------------------------------------
    # ACTUALIZACIÓN DE DATOS BÁSICOS
    # ------------------------------------------------------------------

    def actualizar_perfil(
        self,
        id_usuario: int,
        nombre_completo: str,
        nombre_usuario: str,
    ) -> None:
        """
        Actualiza nombre completo y nombre de usuario del perfil propio.

        Validaciones:
        - nombre_completo no puede estar vacío.
        - nombre_usuario no puede estar vacío.
        - nombre_usuario debe tener al menos 3 caracteres.
        - nombre_usuario NO puede estar en uso por otro usuario.

        Args:
            id_usuario:      ID del usuario en sesión (propietario del perfil).
            nombre_completo: Nuevo nombre completo (mínimo 2 caracteres).
            nombre_usuario:  Nuevo username de login (mínimo 3 caracteres).

        Raises:
            ValueError: Si alguna validación falla.
        """
        nombre_completo = nombre_completo.strip()
        nombre_usuario = nombre_usuario.strip()

        # -- Validaciones --
        if not nombre_completo:
            raise ValueError("El nombre completo no puede estar vacío.")

        if len(nombre_completo) < 2:
            raise ValueError("El nombre completo debe tener al menos 2 caracteres.")

        if not nombre_usuario:
            raise ValueError("El nombre de usuario no puede estar vacío.")

        if len(nombre_usuario) < 3:
            raise ValueError("El nombre de usuario debe tener al menos 3 caracteres.")

        # Verificar que el username no esté siendo usado por otro usuario
        if self._repo.username_existe(nombre_usuario, excluir_id=id_usuario):
            raise ValueError(
                f"El nombre de usuario '{nombre_usuario}' ya está en uso por otro usuario. "
                "Por favor elija uno diferente."
            )

        # -- Persistir --
        self._repo.actualizar_datos_basicos(id_usuario, nombre_completo, nombre_usuario)
        logger.info(
            f"Perfil actualizado para usuario ID {id_usuario}: "
            f"nombre='{nombre_completo}', username='{nombre_usuario}'."
        )

    # ------------------------------------------------------------------
    # CAMBIO DE CONTRASEÑA (con verificación de la actual)
    # ------------------------------------------------------------------

    def cambiar_password(
        self,
        id_usuario: int,
        password_actual: str,
        nueva_password: str,
        confirmar_password: str,
    ) -> None:
        """
        Cambia la contraseña del usuario logueado, verificando que conozca
        su contraseña actual antes de proceder.

        Validaciones (en orden):
        1. nueva_password no puede estar vacía.
        2. nueva_password debe tener mínimo 6 caracteres.
        3. nueva_password debe coincidir con confirmar_password.
        4. password_actual debe ser correcta (verificada contra hash en BD).

        Args:
            id_usuario:        ID del usuario en sesión.
            password_actual:   Contraseña actual en texto plano.
            nueva_password:    Nueva contraseña deseada en texto plano.
            confirmar_password: Repetición de la nueva contraseña.

        Raises:
            ValueError: Si alguna validación de formato falla (UI-level).
            PermissionError: Si la contraseña actual es incorrecta.
        """
        # -- Validaciones de formato --
        if not nueva_password:
            raise ValueError("La nueva contraseña no puede estar vacía.")

        if len(nueva_password) < 6:
            raise ValueError("La nueva contraseña debe tener mínimo 6 caracteres.")

        if nueva_password != confirmar_password:
            raise ValueError("La nueva contraseña y su confirmación no coinciden.")

        # -- Verificar contraseña actual contra el hash en BD --
        usuario = self._repo.obtener_por_id(id_usuario)
        if not usuario:
            raise ValueError("Usuario no encontrado.")

        if not check_password_hash(usuario.password_hash, password_actual):
            # PermissionError indica que el usuario conoce el ID pero no la clave
            raise PermissionError("La contraseña actual es incorrecta.")

        # -- Hashear y persistir la nueva contraseña --
        nuevo_hash = generate_password_hash(nueva_password)
        self._repo.actualizar_password(id_usuario, nuevo_hash)
        logger.info(f"Contraseña cambiada exitosamente para usuario ID {id_usuario}.")
