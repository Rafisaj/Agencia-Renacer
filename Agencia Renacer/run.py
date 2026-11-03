# =============================================================================
# run.py - Punto de Entrada de la Aplicación
# Solo responsable de arrancar el servidor. Usa el Application Factory.
# =============================================================================

import os
from app import create_app

# Crear la instancia de la app usando el factory
app = create_app(os.environ.get('FLASK_ENV', 'development'))

if __name__ == '__main__':
    # Por seguridad la app solo escucha en esta PC (127.0.0.1).
    # Para abrirla desde otro dispositivo de la red, poner APP_HOST=0.0.0.0 en .env:
    # en ese caso el modo debug se desactiva solo (el depurador de Werkzeug
    # permite ejecutar código y nunca debe quedar expuesto en la red).
    host = os.environ.get('APP_HOST', '127.0.0.1')
    port = int(os.environ.get('APP_PORT', 5000))
    debug = bool(app.config.get('DEBUG', False)) and host in ('127.0.0.1', 'localhost')

    app.run(host=host, port=port, debug=debug)

    # --- Producción: usar Waitress (Windows-compatible) ---
    # from waitress import serve
    # serve(app, host=host, port=port)
