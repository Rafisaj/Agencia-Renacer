# =============================================================================
# app/config.py - Configuración centralizada de la aplicación
# Carga variables de entorno desde .env usando python-dotenv
# Principio S (SRP): Solo responsable de la configuración.
# =============================================================================

import os
from dotenv import load_dotenv

# Carga el archivo .env desde la raíz del proyecto
load_dotenv()


class Config:
    """Configuración base común a todos los entornos."""

    # --- Flask ---
    SECRET_KEY = os.environ.get('SECRET_KEY', 'clave-insegura-de-fallback-cambiar')
    APP_NAME = os.environ.get('APP_NAME', 'Sistema Agencia Renacer')
    APP_VERSION = os.environ.get('APP_VERSION', '1.0.0')

    # --- Páginación ---
    ITEMS_PER_PAGE = int(os.environ.get('ITEMS_PER_PAGE', 15))

    # --- Archivos: Logo de Empresa ---
    UPLOAD_FOLDER = os.path.join(os.path.dirname(os.path.dirname(__file__)), 'app', 'static', 'img', 'logos')
    ALLOWED_EXTENSIONS = {'png', 'jpg', 'jpeg'}
    MAX_CONTENT_LENGTH = 2 * 1024 * 1024  # 2 MB máximo

    # --- SQL Server - Parámetros de conexión ---
    DB_SERVER = os.environ.get('DB_SERVER', 'localhost')
    DB_DATABASE = os.environ.get('DB_DATABASE', 'AgenciaRenacer')
    DB_DRIVER = os.environ.get('DB_DRIVER', 'ODBC Driver 18 for SQL Server')
    DB_TRUSTED_CONNECTION = os.environ.get('DB_TRUSTED_CONNECTION', 'yes')
    DB_USERNAME = os.environ.get('DB_USERNAME', '')
    DB_PASSWORD = os.environ.get('DB_PASSWORD', '')

    @classmethod
    def get_connection_string(cls) -> str:
        """
        Construye y retorna la cadena de conexión pyodbc según el método
        de autenticación configurado (Windows o SQL Server Auth).
        """
        base = (
            f"DRIVER={{{cls.DB_DRIVER}}};"
            f"SERVER={cls.DB_SERVER};"
            f"DATABASE={cls.DB_DATABASE};"
        )

        if cls.DB_TRUSTED_CONNECTION.lower() == 'yes':
            # Autenticación integrada de Windows (no requiere usuario/contraseña)
            return base + "Trusted_Connection=yes;TrustServerCertificate=yes;"
        else:
            # Autenticación SQL Server (usuario y contraseña)
            return (
                base
                + f"UID={cls.DB_USERNAME};"
                + f"PWD={cls.DB_PASSWORD};"
                + "TrustServerCertificate=yes;"
            )


class DevelopmentConfig(Config):
    """Configuración para desarrollo local."""
    DEBUG = os.environ.get('FLASK_DEBUG', 'True').lower() in ('1', 'true', 'yes')
    TESTING = False


class ProductionConfig(Config):
    """Configuración para entorno de producción."""
    DEBUG = False
    TESTING = False

    def __init__(self):
        # En producción la SECRET_KEY DEBE venir del entorno
        if not os.environ.get('SECRET_KEY'):
            raise ValueError("SECRET_KEY no definida en entorno de producción.")


class TestingConfig(Config):
    """Configuración para pruebas automatizadas."""
    DEBUG = True
    TESTING = True
    WTF_CSRF_ENABLED = False  # Las pruebas automáticas no envían token CSRF


# Mapa de configuraciones disponibles para el Application Factory
config_map = {
    'development': DevelopmentConfig,
    'production': ProductionConfig,
    'testing': TestingConfig,
    'default': DevelopmentConfig,
}
