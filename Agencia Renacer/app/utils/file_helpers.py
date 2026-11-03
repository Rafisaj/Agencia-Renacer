# =============================================================================
# app/utils/file_helpers.py - Utilidades para Manejo de Archivos
#
# PRINCIPIO S (SRP): Solo responsable de validar y persistir archivos
#   subidos (logos, imágenes). Sin lógica de negocio ni acceso a BD.
# =============================================================================

import os
import uuid
import logging
from werkzeug.utils import secure_filename

logger = logging.getLogger(__name__)

# Extensiones permitidas para logos de empresa
ALLOWED_EXTENSIONS = {'png', 'jpg', 'jpeg'}


def allowed_file(filename: str, extensiones: set = None) -> bool:
    """
    Verifica si el archivo tiene una extensión permitida.

    Args:
        filename: Nombre del archivo a validar.
        extensiones: Conjunto de extensiones permitidas (sin punto).
                     Por defecto usa ALLOWED_EXTENSIONS.

    Returns:
        True si la extensión está permitida, False si no.
    """
    if extensiones is None:
        extensiones = ALLOWED_EXTENSIONS

    if '.' not in filename:
        return False

    ext = filename.rsplit('.', 1)[1].lower()
    return ext in extensiones


def save_logo(archivo, upload_folder: str) -> str:
    """
    Valida y guarda un archivo de logo en la carpeta de uploads.

    Genera un nombre único usando UUID para evitar colisiones y
    sobreescrituras accidentales.

    Args:
        archivo: Objeto FileStorage de Werkzeug (request.files['campo']).
        upload_folder: Ruta absoluta o relativa de la carpeta destino.

    Returns:
        str: Ruta relativa del archivo guardado (para guardar en BD).
             Ej: '/static/img/logos/a3b4c5d6.png'

    Raises:
        ValueError: Si el archivo no tiene nombre o extensión inválida.
        OSError: Si falla la escritura en disco.
    """
    if not archivo or archivo.filename == '':
        raise ValueError("No se proporcionó ningún archivo de imagen.")

    if not allowed_file(archivo.filename):
        extensiones_str = ', '.join(sorted(ALLOWED_EXTENSIONS))
        raise ValueError(
            f"Tipo de archivo no permitido. Solo se aceptan: {extensiones_str}."
        )

    # Sanitizar el nombre original y extraer extensión
    filename_seguro = secure_filename(archivo.filename)
    if '.' not in filename_seguro:
        raise ValueError("El nombre del archivo no es válido.")
    extension = filename_seguro.rsplit('.', 1)[1].lower()

    # Verificar que el contenido sea realmente una imagen PNG/JPEG
    # (la extensión sola se puede falsificar renombrando cualquier archivo)
    try:
        from PIL import Image
        imagen = Image.open(archivo.stream)
        imagen.verify()
        if imagen.format not in ('PNG', 'JPEG'):
            raise ValueError
    except Exception:
        raise ValueError("El archivo no es una imagen PNG o JPG válida.")
    finally:
        archivo.stream.seek(0)

    # Generar nombre único para evitar colisiones
    nombre_unico = f"{uuid.uuid4().hex}.{extension}"

    # Asegurar que la carpeta de destino existe
    os.makedirs(upload_folder, exist_ok=True)

    ruta_completa = os.path.join(upload_folder, nombre_unico)
    archivo.save(ruta_completa)

    logger.info(f"Logo guardado: {ruta_completa}")

    # Retornar la ruta relativa para almacenar en la BD
    # Normalizar con barras forward para URLs
    ruta_relativa = f"/static/img/logos/{nombre_unico}"
    return ruta_relativa
