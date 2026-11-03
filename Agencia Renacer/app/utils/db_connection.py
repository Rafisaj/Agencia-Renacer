# =============================================================================
# app/utils/db_connection.py - Manejador de Conexión a SQL Server
# Principio S (SRP): Solo responsable de gestionar conexiones pyodbc.
# Principio D (DIP): La cadena de conexión se inyecta desde la config,
#                    no se hardcodea aquí.
# =============================================================================

import pyodbc
import logging
from contextlib import contextmanager
from flask import current_app

logger = logging.getLogger(__name__)


def get_db_connection() -> pyodbc.Connection:
    """
    Crea y retorna una conexión directa a SQL Server usando pyodbc.

    La cadena de conexión se obtiene desde la configuración de Flask
    (Config.get_connection_string()), que a su vez la construye desde
    las variables de entorno del archivo .env.

    Returns:
        pyodbc.Connection: Objeto de conexión activo a SQL Server.

    Raises:
        pyodbc.Error: Si la conexión falla (driver no encontrado,
                       servidor inaccesible, credenciales incorrectas).
    """
    connection_string = current_app.config['CONNECTION_STRING']

    try:
        conn = pyodbc.connect(connection_string, timeout=30)
        # Autocommit=False por defecto, control de transacciones manual
        conn.autocommit = False
        logger.debug("Conexión a SQL Server establecida exitosamente.")
        return conn
    except pyodbc.Error as e:
        logger.error(f"Error al conectar a SQL Server: {e}")
        raise


@contextmanager
def get_db_cursor(commit: bool = False):
    """
    Context manager que proporciona un cursor de base de datos seguro.

    Gestiona automáticamente:
    - Apertura y cierre de la conexión.
    - Apertura y cierre del cursor.
    - COMMIT en operaciones de escritura (si commit=True).
    - ROLLBACK automático en caso de excepción.

    Args:
        commit (bool): Si es True, ejecuta COMMIT al final. Default False.

    Yields:
        tuple: (connection, cursor) para uso en repositorios.

    Usage en repositorios:
        with get_db_cursor(commit=True) as (conn, cursor):
            cursor.execute("INSERT INTO ...")
            # El commit y cierre son automáticos
    """
    conn = None
    cursor = None
    try:
        conn = get_db_connection()
        cursor = conn.cursor()
        yield conn, cursor

        if commit:
            conn.commit()
            logger.debug("Transacción confirmada (COMMIT).")

    except pyodbc.Error as e:
        if conn:
            conn.rollback()
            logger.error(f"Error de BD. ROLLBACK ejecutado. Detalle: {e}")
        raise

    except Exception as e:
        if conn:
            conn.rollback()
            logger.error(f"Error inesperado. ROLLBACK ejecutado. Detalle: {e}")
        raise

    finally:
        if cursor:
            cursor.close()
        if conn:
            conn.close()
            logger.debug("Conexión a SQL Server cerrada.")


def test_connection() -> dict:
    """
    Verifica que la conexión a SQL Server esté funcionando.
    Útil para el endpoint de healthcheck o diagnóstico inicial.

    Returns:
        dict: {"success": bool, "message": str, "server_version": str}
    """
    try:
        with get_db_cursor() as (conn, cursor):
            cursor.execute("SELECT @@VERSION AS version, @@SERVERNAME AS server;")
            row = cursor.fetchone()
            return {
                "success": True,
                "message": "Conexión exitosa a SQL Server.",
                "server": row.server,
                "version": row.version[:50] + "...",  # Truncar versión larga
            }
    except Exception as e:
        return {
            "success": False,
            "message": f"Fallo de conexión: {str(e)}",
            "server": None,
            "version": None,
        }
