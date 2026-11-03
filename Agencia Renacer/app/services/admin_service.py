# =============================================================================
# app/services/admin_service.py - Servicio de Administración del Sistema
#
# PRINCIPIO S (SRP): Contiene TODA la lógica de negocio para:
#   - Gestión de usuarios (crear, modificar, desactivar, cambiar password).
#   - Configuración de la empresa (actualizar datos, subir logo).
#
# PRINCIPIO D (DIP): Recibe el cursor pyodbc inyectado. No abre conexiones.
# PRINCIPIO O (OCP): Para agregar módulos de admin, solo se extienden estos métodos.
# =============================================================================

import logging
import os
import re
from typing import Optional, List, Dict, Any

import pyodbc
from werkzeug.security import generate_password_hash

from app.repositories.usuario_repo import UsuarioRepository
from app.repositories.configuracion_repo import ConfiguracionRepository
from app.repositories.vehiculo_repo import VehiculoRepository
from app.utils.file_helpers import allowed_file, save_logo

logger = logging.getLogger(__name__)

# Constantes de validación
MIN_PASSWORD_LEN = 6
MIN_USERNAME_LEN = 3


class AdminService:
    """
    Servicio de lógica de negocio para la administración del sistema.
    Agrupa usuarios + configuración + flota de vehículos por cohesión funcional (módulo Admin).
    """

    def __init__(self, cursor: pyodbc.Cursor):
        self._usuario_repo = UsuarioRepository(cursor)
        self._config_repo = ConfiguracionRepository(cursor)
        self._vehiculo_repo = VehiculoRepository(cursor)

    # =========================================================================
    # GESTIÓN DE USUARIOS
    # =========================================================================

    def listar_usuarios(self) -> List[Dict[str, Any]]:
        """Retorna todos los usuarios con su rol para mostrar en la tabla admin."""
        usuarios = self._usuario_repo.obtener_todos()
        return [u.to_dict() for u in usuarios]

    def obtener_usuario(self, id_usuario: int) -> Optional[Dict[str, Any]]:
        """Obtiene un usuario por ID para prellenar el formulario de edición."""
        usuario = self._usuario_repo.obtener_por_id(id_usuario)
        if not usuario:
            raise ValueError(f"No se encontró el usuario con ID #{id_usuario}.")
        return usuario.to_dict()

    def obtener_roles(self) -> List[Dict[str, Any]]:
        """Retorna los roles disponibles para el select del formulario."""
        return self._usuario_repo.obtener_roles()

    def crear_usuario(
        self,
        nombre_usuario: str,
        nombre_completo: str,
        password: str,
        id_rol: int,
    ) -> int:
        """
        Crea un nuevo usuario aplicando todas las reglas de negocio:
        1. Nombre de usuario único y mínimo 3 caracteres.
        2. Nombre completo obligatorio.
        3. Contraseña mínimo 6 caracteres.
        4. Hasheo seguro con PBKDF2 (Werkzeug).

        Returns:
            int: ID del usuario recién creado.

        Raises:
            ValueError: Si alguna validación falla.
        """
        nombre_usuario = str(nombre_usuario).strip().lower()
        nombre_completo = str(nombre_completo).strip()
        password = str(password)

        # --- Validaciones ---
        if len(nombre_usuario) < MIN_USERNAME_LEN:
            raise ValueError(
                f"El nombre de usuario debe tener al menos {MIN_USERNAME_LEN} caracteres."
            )
        if not nombre_completo:
            raise ValueError("El nombre completo es obligatorio.")
        if len(password) < MIN_PASSWORD_LEN:
            raise ValueError(
                f"La contraseña debe tener al menos {MIN_PASSWORD_LEN} caracteres."
            )
        if not id_rol or int(id_rol) <= 0:
            raise ValueError("Debe seleccionar un rol válido.")

        # Verificar unicidad del username
        if self._usuario_repo.username_existe(nombre_usuario):
            raise ValueError(
                f"El nombre de usuario '{nombre_usuario}' ya está registrado en el sistema."
            )

        # Hashear contraseña con PBKDF2
        password_hash = generate_password_hash(password)

        nuevo_id = self._usuario_repo.crear(
            nombre_usuario=nombre_usuario,
            nombre_completo=nombre_completo,
            password_hash=password_hash,
            id_rol=int(id_rol),
        )

        logger.info(
            f"Usuario creado: '{nombre_usuario}' | ID: {nuevo_id} | Rol ID: {id_rol}"
        )
        return nuevo_id

    def modificar_usuario(
        self,
        id_usuario: int,
        nombre_completo: str,
        id_rol: int,
        estado: int,
        id_usuario_sesion: int,
    ) -> bool:
        """
        Actualiza nombre completo, rol y estado de un usuario.

        Reglas de seguridad:
        - Si se intenta desactivar al usuario logueado: rechazar.
        - Si quedaría 0 admins activos: rechazar.

        Returns:
            True si la actualización fue exitosa.

        Raises:
            ValueError: Si alguna regla de seguridad se viola.
        """
        nombre_completo = str(nombre_completo).strip()
        if not nombre_completo:
            raise ValueError("El nombre completo no puede estar vacío.")

        id_rol = int(id_rol)
        estado = int(estado)

        # Regla: no puede desactivarse a sí mismo
        if id_usuario == id_usuario_sesion and estado == 0:
            raise ValueError(
                "No puede desactivar su propia cuenta mientras tiene la sesión activa."
            )

        # Regla: debe quedar al menos 1 admin activo
        # Si el usuario es admin y se está desactivando o cambiando de rol
        usuario_actual = self._usuario_repo.obtener_por_id(id_usuario)
        if not usuario_actual:
            raise ValueError(f"Usuario #{id_usuario} no encontrado.")

        es_admin_actual = usuario_actual.nombre_rol.lower() == 'admin'
        roles = self._usuario_repo.obtener_roles()
        rol_nuevo = next((r for r in roles if r['id_rol'] == id_rol), None)
        cambia_de_admin = es_admin_actual and (
            rol_nuevo is None or rol_nuevo['nombre_rol'].lower() != 'admin'
        )

        if (es_admin_actual and estado == 0) or cambia_de_admin:
            admins_activos = self._usuario_repo.contar_admins_activos()
            if admins_activos <= 1:
                raise ValueError(
                    "No se puede desactivar o cambiar el rol del único administrador activo del sistema."
                )

        return self._usuario_repo.actualizar_usuario(
            id_usuario=id_usuario,
            nombre_completo=nombre_completo,
            id_rol=id_rol,
            estado=estado,
        )

    def cambiar_password(self, id_usuario: int, nueva_password: str) -> None:
        """
        Actualiza el hash de contraseña de un usuario.

        Args:
            id_usuario: ID del usuario.
            nueva_password: Nueva contraseña en texto plano (mínimo 6 chars).

        Raises:
            ValueError: Si la contraseña no cumple el mínimo de caracteres.
        """
        nueva_password = str(nueva_password)
        if len(nueva_password) < MIN_PASSWORD_LEN:
            raise ValueError(
                f"La nueva contraseña debe tener al menos {MIN_PASSWORD_LEN} caracteres."
            )

        nuevo_hash = generate_password_hash(nueva_password)
        self._usuario_repo.actualizar_password(id_usuario, nuevo_hash)
        logger.info(f"Contraseña actualizada para usuario ID {id_usuario}.")

    def desactivar_usuario(self, id_usuario: int, id_usuario_sesion: int) -> bool:
        """
        Desactiva un usuario (borrado lógico estado=0).

        Reglas de seguridad:
        - No puede desactivarse a sí mismo.
        - Debe quedar al menos 1 admin activo.

        Returns:
            True si la desactivación fue exitosa.

        Raises:
            ValueError: Si alguna regla de seguridad se viola.
        """
        if id_usuario == id_usuario_sesion:
            raise ValueError(
                "No puede desactivar su propia cuenta. Pida a otro administrador que lo haga."
            )

        usuario = self._usuario_repo.obtener_por_id(id_usuario)
        if not usuario:
            raise ValueError(f"Usuario #{id_usuario} no encontrado.")

        if usuario.nombre_rol.lower() == 'admin':
            admins_activos = self._usuario_repo.contar_admins_activos()
            if admins_activos <= 1:
                raise ValueError(
                    "No se puede desactivar al único administrador activo. "
                    "Cree o active otro administrador primero."
                )

        return self._usuario_repo.desactivar_usuario(id_usuario)

    # =========================================================================
    # CONFIGURACIÓN DE EMPRESA
    # =========================================================================

    def obtener_configuracion_empresa(self) -> Dict[str, Any]:
        """
        Retorna la configuración actual de la empresa.

        Raises:
            RuntimeError: Si no existe ninguna configuración (tabla vacía).
        """
        config = self._config_repo.obtener_configuracion()
        if not config:
            raise RuntimeError(
                "No se encontró la configuración de la empresa en la base de datos."
            )
        return config

    def actualizar_configuracion(self, datos: Dict[str, Any]) -> bool:
        """
        Valida y guarda los datos de configuración de la empresa.

        Validaciones:
        - Razón Social: obligatoria.
        - RUC Nicaragua: Jurídico (J + 12 dígitos) o Natural (13 dígitos).
        - Serie de factura: obligatoria.

        Returns:
            True si la actualización fue exitosa.

        Raises:
            ValueError: Si algún campo es inválido.
        """
        razon_social = str(datos.get('razon_social', '')).strip()
        ruc = str(datos.get('ruc', '')).strip().upper()
        serie_factura = str(datos.get('serie_factura', '')).strip()

        if not razon_social:
            raise ValueError("La razón social es obligatoria.")

        if not ruc:
            raise ValueError("El número RUC es obligatorio.")

        if not self._validar_ruc_nicaragua(ruc):
            raise ValueError(
                "Formato de RUC inválido. "
                "Use: Jurídico (J seguido de 12 dígitos) o Natural (13 dígitos numéricos)."
            )

        if not serie_factura:
            raise ValueError("La serie de factura es obligatoria.")

        datos['razon_social'] = razon_social
        datos['ruc'] = ruc
        datos['serie_factura'] = serie_factura

        return self._config_repo.actualizar_configuracion(datos)

    def subir_logo(self, archivo, upload_folder: str) -> str:
        """
        Valida y guarda el logo de la empresa, actualizando la BD.

        Args:
            archivo: Objeto FileStorage de Werkzeug.
            upload_folder: Ruta de la carpeta de logos en el servidor.

        Returns:
            str: Ruta relativa del logo guardado.

        Raises:
            ValueError: Si el archivo no es válido (tipo o tamaño).
        """
        ruta_logo = save_logo(archivo, upload_folder)
        self._config_repo.actualizar_logo(ruta_logo)
        logger.info(f"Logo de empresa actualizado: {ruta_logo}")
        return ruta_logo

    # =========================================================================
    # GESTIÓN DE FLOTA DE VEHÍCULOS
    # =========================================================================

    def listar_vehiculos(self, solo_activos: bool = False) -> List[Dict[str, Any]]:
        """Retorna todos los vehículos registrados con sus estadísticas."""
        vehiculos = self._vehiculo_repo.obtener_todos(solo_activos=solo_activos)
        return [v.to_dict() for v in vehiculos]

    def obtener_vehiculo(self, id_vehiculo: int) -> Dict[str, Any]:
        """Obtiene un vehículo por ID para edición o consulta."""
        vehiculo = self._vehiculo_repo.obtener_por_id(id_vehiculo)
        if not vehiculo:
            raise ValueError(f"No se encontró el vehículo con ID #{id_vehiculo}.")
        return vehiculo.to_dict()

    def crear_vehiculo(
        self,
        placa: str,
        marca: str,
        modelo: str,
        capacidad_cajas: Any,
        estado: str = 'DISPONIBLE'
    ) -> int:
        """
        Registra un nuevo vehículo en la flota con validaciones de negocio.
        """
        placa_limpia = (placa or '').strip().upper()
        if not placa_limpia or len(placa_limpia) < 4:
            raise ValueError("La placa del vehículo es obligatoria (mínimo 4 caracteres, ej: M-234567).")

        if self._vehiculo_repo.existe_placa(placa_limpia):
            raise ValueError(f"Ya existe un vehículo registrado con la placa '{placa_limpia}'.")

        marca_limpia = (marca or '').strip()
        modelo_limpio = (modelo or '').strip()
        if not marca_limpia or not modelo_limpio:
            raise ValueError("La marca y modelo del vehículo son campos obligatorios.")

        try:
            capacidad = int(capacidad_cajas)
            if capacidad < 1 or capacidad > 10000:
                raise ValueError()
        except (ValueError, TypeError):
            raise ValueError("La capacidad de carga debe ser un número entero positivo entre 1 y 10,000 cajas.")

        estado_limpio = (estado or 'DISPONIBLE').strip().upper()
        if estado_limpio not in ('DISPONIBLE', 'EN_RUTA', 'MANTENIMIENTO', 'INACTIVO'):
            estado_limpio = 'DISPONIBLE'

        nuevo_id = self._vehiculo_repo.crear(
            placa=placa_limpia,
            marca=marca_limpia,
            modelo=modelo_limpio,
            capacidad_cajas=capacidad,
            estado=estado_limpio
        )
        logger.info(f"Vehículo creado #{nuevo_id} - Placa: {placa_limpia} ({marca_limpia} {modelo_limpio})")
        return nuevo_id

    def actualizar_vehiculo(
        self,
        id_vehiculo: int,
        placa: str,
        marca: str,
        modelo: str,
        capacidad_cajas: Any,
        estado: str
    ) -> bool:
        """
        Actualiza los datos de un vehículo existente.
        """
        # Verificar existencia
        vehiculo_actual = self._vehiculo_repo.obtener_por_id(id_vehiculo)
        if not vehiculo_actual:
            raise ValueError(f"No se encontró el vehículo con ID #{id_vehiculo}.")

        placa_limpia = (placa or '').strip().upper()
        if not placa_limpia or len(placa_limpia) < 4:
            raise ValueError("La placa del vehículo es obligatoria (mínimo 4 caracteres, ej: M-234567).")

        if self._vehiculo_repo.existe_placa(placa_limpia, excluir_id=id_vehiculo):
            raise ValueError(f"Ya existe otro vehículo registrado con la placa '{placa_limpia}'.")

        marca_limpia = (marca or '').strip()
        modelo_limpio = (modelo or '').strip()
        if not marca_limpia or not modelo_limpio:
            raise ValueError("La marca y modelo del vehículo son campos obligatorios.")

        try:
            capacidad = int(capacidad_cajas)
            if capacidad < 1 or capacidad > 10000:
                raise ValueError()
        except (ValueError, TypeError):
            raise ValueError("La capacidad de carga debe ser un número entero positivo entre 1 y 10,000 cajas.")

        estado_limpio = (estado or vehiculo_actual.estado).strip().upper()
        if estado_limpio not in ('DISPONIBLE', 'EN_RUTA', 'MANTENIMIENTO', 'INACTIVO'):
            estado_limpio = vehiculo_actual.estado

        ok = self._vehiculo_repo.actualizar(
            id_vehiculo=id_vehiculo,
            placa=placa_limpia,
            marca=marca_limpia,
            modelo=modelo_limpio,
            capacidad_cajas=capacidad,
            estado=estado_limpio
        )
        logger.info(f"Vehículo #{id_vehiculo} actualizado exitosamente: {placa_limpia}")
        return ok

    def cambiar_estado_vehiculo(self, id_vehiculo: int, nuevo_estado: str) -> bool:
        """Cambia rápidamente el estado operativo de un vehículo."""
        estado_limpio = (nuevo_estado or '').strip().upper()
        if estado_limpio not in ('DISPONIBLE', 'EN_RUTA', 'MANTENIMIENTO', 'INACTIVO'):
            raise ValueError(f"El estado '{nuevo_estado}' no es válido.")

        vehiculo = self._vehiculo_repo.obtener_por_id(id_vehiculo)
        if not vehiculo:
            raise ValueError(f"No se encontró el vehículo con ID #{id_vehiculo}.")

        ok = self._vehiculo_repo.cambiar_estado(id_vehiculo, estado_limpio)
        logger.info(f"Vehículo #{id_vehiculo} ({vehiculo.placa}) cambió estado a: {estado_limpio}")
        return ok

    def eliminar_vehiculo(self, id_vehiculo: int) -> Dict[str, Any]:
        """
        Elimina o desactiva un vehículo garantizando integridad referencial.
        """
        vehiculo = self._vehiculo_repo.obtener_por_id(id_vehiculo)
        if not vehiculo:
            raise ValueError(f"No se encontró el vehículo con ID #{id_vehiculo}.")

        usos = self._vehiculo_repo.contar_usos(id_vehiculo)
        total_usos = usos['total_rutas'] + usos['total_ventas']

        if total_usos > 0:
            # Desactivación lógica para proteger historial fiscal y de distribución
            self._vehiculo_repo.cambiar_estado(id_vehiculo, 'INACTIVO')
            logger.info(f"Vehículo #{id_vehiculo} ({vehiculo.placa}) desactivado por historial ({total_usos} registros).")
            return {
                'accion': 'desactivado',
                'mensaje': f"El vehículo {vehiculo.placa} cuenta con {usos['total_rutas']} rutas y {usos['total_ventas']} despachos en historial. Se ha marcado como INACTIVO para preservar los registros."
            }
        else:
            self._vehiculo_repo.eliminar(id_vehiculo)
            logger.info(f"Vehículo #{id_vehiculo} ({vehiculo.placa}) eliminado físicamente.")
            return {
                'accion': 'eliminado',
                'mensaje': f"Vehículo {vehiculo.placa} eliminado exitosamente del catálogo."
            }

    # =========================================================================
    # HELPERS PRIVADOS
    # =========================================================================

    @staticmethod
    def _validar_ruc_nicaragua(ruc: str) -> bool:
        """
        Valida el formato del RUC nicaragüense según normativa DGI.

        Formatos válidos:
        - Jurídico: J + exactamente 12 dígitos  → 'J031000000001'
        - Natural:  exactamente 13 dígitos       → '0010102560006J' (o variantes)

        En la práctica, la DGI también usa formatos alfanuméricos para
        personas naturales; aquí se valida el subconjunto más común.
        """
        # Jurídico: empieza con J seguido de 12 dígitos
        if re.match(r'^J\d{12}$', ruc):
            return True
        # Natural: 13 dígitos numéricos
        if re.match(r'^\d{13}$', ruc):
            return True
        # Persona natural con letra al final (formato extendido)
        if re.match(r'^\d{13}[A-Z]$', ruc):
            return True
        return False
