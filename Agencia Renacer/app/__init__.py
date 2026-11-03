# =============================================================================
# app/__init__.py - Application Factory Pattern (FASE 2 - ACTUALIZADO)
# =============================================================================

import os
import logging
from datetime import timedelta
from flask import Flask
from flask_wtf.csrf import CSRFProtect
from app.config import config_map

# Protección CSRF global: todo POST debe traer un token válido
csrf = CSRFProtect()


def create_app(config_name: str = None) -> Flask:
    """
    Application Factory: crea y configura la instancia de Flask.

    Args:
        config_name (str): 'development', 'production', 'testing', o None.

    Returns:
        Flask: La instancia de la aplicación completamente configurada.
    """

    # --- 1. Instanciar la aplicación Flask ---
    app = Flask(
        __name__,
        template_folder='templates',
        static_folder='static',
    )

    # --- 2. Cargar Configuración ---
    if config_name is None:
        config_name = os.environ.get('FLASK_ENV', 'development')

    config_class = config_map.get(config_name, config_map['default'])
    app.config.from_object(config_class)
    app.config['CONNECTION_STRING'] = config_class.get_connection_string()

    # --- Duración de la sesión (una jornada de trabajo) ---
    app.config['PERMANENT_SESSION_LIFETIME'] = timedelta(hours=12)

    # --- Cookies de sesión más seguras ---
    app.config['SESSION_COOKIE_HTTPONLY'] = True
    app.config['SESSION_COOKIE_SAMESITE'] = 'Lax'

    # --- Protección CSRF ---
    csrf.init_app(app)

    # --- 3. Configurar Logging ---
    _configure_logging(app)
    app.logger.info(
        f"Aplicación '{app.config['APP_NAME']}' v{app.config['APP_VERSION']} "
        f"iniciada en modo '{config_name}'."
    )

    # --- 4. Registrar Blueprints (Rutas) ---
    _register_blueprints(app)

    # --- 5. Registrar Manejadores de Errores Globales ---
    _register_error_handlers(app)

    # --- 6. Inyectar variables globales en Jinja2 ---
    _register_template_globals(app)

    return app


def _configure_logging(app: Flask) -> None:
    """Configura el sistema de logging de la aplicación."""
    log_level = logging.DEBUG if app.config.get('DEBUG') else logging.INFO
    logging.basicConfig(
        level=log_level,
        format='[%(asctime)s] %(levelname)s in %(module)s: %(message)s',
        datefmt='%Y-%m-%d %H:%M:%S',
    )


def _register_blueprints(app: Flask) -> None:
    """
    Registra todos los blueprints de la aplicación.
    Principio O (OCP): Para agregar un nuevo módulo, solo se añade
    una línea aquí sin modificar el resto del factory.
    """
    # --- Autenticación ---
    from app.routes.auth_routes import auth_bp
    app.register_blueprint(auth_bp, url_prefix='/auth')

    # --- Dashboard ---
    from app.routes.dashboard_routes import dashboard_bp
    app.register_blueprint(dashboard_bp, url_prefix='/')

    # --- Clientes ---
    from app.routes.clientes_routes import clientes_bp
    app.register_blueprint(clientes_bp, url_prefix='/clientes')

    # --- Ventas ---
    from app.routes.ventas_routes import ventas_bp
    app.register_blueprint(ventas_bp, url_prefix='/ventas')

    # --- Productos ---
    from app.routes.productos_routes import productos_bp
    app.register_blueprint(productos_bp, url_prefix='/productos')

    # --- Facturación Fiscal (Fase 5) ---
    from app.routes.facturas_routes import facturas_bp
    app.register_blueprint(facturas_bp, url_prefix='/facturas')

    # --- Reportes Gerenciales (Fase 5) ---
    from app.routes.reportes_routes import reportes_bp
    app.register_blueprint(reportes_bp, url_prefix='/reportes')

    # --- Administración: Usuarios y Configuración (Fase 6) ---
    from app.routes.admin_routes import admin_bp
    app.register_blueprint(admin_bp, url_prefix='/admin')

    # --- Perfil del Usuario Logueado ---
    from app.routes.perfil_routes import perfil_bp
    app.register_blueprint(perfil_bp, url_prefix='/perfil')

    # --- Módulo del Chofer (Fase 7) ---
    from app.routes.chofer_routes import chofer_bp
    app.register_blueprint(chofer_bp, url_prefix='/chofer')

    app.logger.info("Blueprints registrados exitosamente.")




def _register_error_handlers(app: Flask) -> None:
    """Registra manejadores globales para errores HTTP comunes."""
    from flask import render_template, request, flash, redirect, url_for, jsonify
    from flask_wtf.csrf import CSRFError

    @app.errorhandler(CSRFError)
    def csrf_error(error):
        app.logger.warning(f"Token CSRF inválido en {request.path}: {error.description}")
        if request.is_json or 'application/json' in request.headers.get('Accept', ''):
            return jsonify({'ok': False, 'error': 'La sesión del formulario expiró. Recargue la página.'}), 400
        flash('El formulario expiró o no es válido. Por favor, inténtelo de nuevo.', 'warning')
        return redirect(request.referrer or url_for('dashboard.index'))

    @app.errorhandler(404)
    def not_found_error(error):
        return render_template('errors/404.html'), 404

    @app.errorhandler(403)
    def forbidden_error(error):
        return render_template('errors/403.html'), 403

    @app.errorhandler(500)
    def internal_error(error):
        app.logger.error(f"Error 500: {error}")
        return render_template('errors/500.html'), 500


def _register_template_globals(app: Flask) -> None:
    """
    Inyecta variables y funciones disponibles globalmente en todas
    las plantillas Jinja2 sin necesidad de pasarlas en cada render_template().

    FASE 2: Agrega `current_user` (dict desde flask.session) disponible
    en TODOS los templates automáticamente — incluido base.html.
    """
    from flask import session
    from app.utils.decorators import tiene_rol

    @app.context_processor
    def inject_globals():
        # Obtener el usuario desde la sesión (o dict vacío si no hay sesión)
        current_user = session.get('usuario', {})
        return {
            'app_name': app.config.get('APP_NAME', 'Agencia Renacer'),
            'app_version': app.config.get('APP_VERSION', '1.0.0'),
            'current_user': current_user,
            # Helper para verificar si hay sesión activa en los templates
            'is_authenticated': bool(current_user),
            # Helper para mostrar/ocultar opciones según el rol: tiene_rol('Admin', 'Vendedor')
            'tiene_rol': tiene_rol,
        }
