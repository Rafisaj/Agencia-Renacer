# =============================================================================
# app/services/auth_service.py - Servicio de Autenticación
#
# PRINCIPIO S (SRP): Solo contiene lógica de autenticación:
#   - Verificar credenciales (hash comparison).
#   - Crear nuevos usuarios (hashear contraseña).
#   - NO maneja sesiones (eso es responsabilidad de auth_routes.py).
#   - NO ejecuta SQL (eso es responsabilidad de UsuarioRepository).
#
# PRINCIPIO D (DIP): Recibe el cursor de BD inyectado; no abre conexiones.
# =============================================================================

import logging
from typing import Optional

import pyodbc
from werkzeug.security import check_password_hash, generate_password_hash

from app.models.usuario import Usuario
from app.repositories.usuario_repo import UsuarioRepository

logger = logging.getLogger(__name__)


class AuthService:
    """
    Servicio de lógica de negocio para autenticación de usuarios.

    Principio D (DIP): El cursor pyodbc se inyecta en el constructor.
    La ruta abre la conexión y pasa el cursor; este servicio no sabe
    cómo se conecta a la base de datos.
    """

    def __init__(self, cursor: pyodbc.Cursor):
        self._usuario_repo = UsuarioRepository(cursor)

    # ------------------------------------------------------------------
    # AUTENTICACIÓN
    # ------------------------------------------------------------------

    def autenticar(self, username: str, password: str) -> Optional[Usuario]:
        """
        Verifica las credenciales del usuario contra la base de datos.

        Flujo:
        1. Buscar el usuario activo por username (vía repositorio).
        2. Si no existe, retornar None (sin revelar si el usuario existe).
        3. Verificar el password contra el hash almacenado (Werkzeug PBKDF2).
        4. Retornar el objeto Usuario si todo es correcto, None si no.

        Args:
            username: Nombre de usuario ingresado en el formulario.
            password:  Contraseña en texto plano ingresada en el formulario.

        Returns:
            Usuario: Objeto con todos los datos si las credenciales son válidas.
            None: Si el usuario no existe, está inactivo, o la contraseña es incorrecta.
        """
        # Paso 1: Buscar usuario (el repo ya filtra por activo=1)
        usuario = self._usuario_repo.obtener_por_username(username)

        if usuario is None:
            # No revelar si el username existe (evita enumeración de usuarios)
            logger.warning(f"Intento de login fallido: usuario '{username}' no encontrado.")
            return None

        # Paso 2: Verificar contraseña con hash
        if not check_password_hash(usuario.password_hash, password):
            logger.warning(
                f"Intento de login fallido: contraseña incorrecta para '{username}'."
            )
            return None

        logger.info(f"Login exitoso: '{username}' (Rol: {usuario.nombre_rol}).")
        return usuario

    # ------------------------------------------------------------------
    # REGISTRO DE NUEVOS USUARIOS
    # ------------------------------------------------------------------

    def registrar(
        self,
        nombre_usuario: str,
        nombre_completo: str,
        password: str,
        id_rol: int,
        email: str = None,
    ) -> Usuario:
        """
        Registra un nuevo usuario hasheando la contraseña antes de guardar.

        Flujo:
        1. Validar que el username no esté duplicado.
        2. Hashear la contraseña con PBKDF2-SHA256 (Werkzeug).
        3. Persistir en BD vía repositorio.
        4. Retornar el Usuario creado.

        Args:
            password: Contraseña en texto plano. NUNCA se almacena directamente.

        Returns:
            Usuario: El usuario recién creado.

        Raises:
            ValueError: Si el username ya está en uso.
        """
        # Validación de negocio: username único
        if self._usuario_repo.username_existe(nombre_usuario):
            raise ValueError(
                f"El nombre de usuario '{nombre_usuario}' ya está en uso. "
                "Por favor elija otro."
            )

        # Hashear contraseña con el método por defecto de Werkzeug (pbkdf2:sha256)
        password_hash = generate_password_hash(password)

        # Persistir usuario
        id_nuevo = self._usuario_repo.crear(
            nombre_usuario=nombre_usuario,
            nombre_completo=nombre_completo,
            password_hash=password_hash,
            id_rol=id_rol,
            email=email,
        )

        # Retornar el objeto de dominio completo
        usuario_creado = self._usuario_repo.obtener_por_id(id_nuevo)
        logger.info(f"Usuario '{nombre_usuario}' registrado exitosamente.")
        return usuario_creado

    def cambiar_password(
        self,
        id_usuario: int,
        password_actual: str,
        password_nueva: str,
    ) -> bool:
        """
        Cambia la contraseña de un usuario verificando la actual primero.

        Returns:
            bool: True si el cambio fue exitoso, False si la contraseña actual es incorrecta.
        """
        usuario = self._usuario_repo.obtener_por_id(id_usuario)
        if not usuario or not check_password_hash(usuario.password_hash, password_actual):
            return False

        nuevo_hash = generate_password_hash(password_nueva)
        self._usuario_repo.actualizar_password(id_usuario, nuevo_hash)
        return True
