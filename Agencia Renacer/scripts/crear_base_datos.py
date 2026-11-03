# =============================================================================
# scripts/crear_base_datos.py - Crea o actualiza la BD AgenciaRenacer
#
# Ejecuta, en el orden correcto, el script principal y todos los seeds.
# Todos los scripts son idempotentes: se puede correr varias veces.
#
# Uso (desde la carpeta "Agencia Renacer", con el venv activo):
#     python scripts/crear_base_datos.py            -> crea o actualiza
#     python scripts/crear_base_datos.py --reset    -> BORRA la BD y la crea de cero
# =============================================================================

import os
import re
import sys
import pathlib

import pyodbc
from dotenv import load_dotenv

RAIZ = pathlib.Path(__file__).resolve().parent.parent      # carpeta "Agencia Renacer"
SCRIPTS = RAIZ / 'scripts'

ORDEN = [
    RAIZ.parent / 'SQLQueryBasedeDatos.sql',   # estructura (tablas, restricciones, índices)
    SCRIPTS / 'fase7_tablas_chofer.sql',       # rutas del chofer (ya incluidas, no cambia nada)
    SCRIPTS / 'seed_fase1_usuarios.sql',       # roles + usuarios de prueba
    SCRIPTS / 'seed_fase3.sql',                # categorías, productos y clientes
    SCRIPTS / 'seed_fase4.sql',                # vehículos y movimientos de ejemplo
    SCRIPTS / 'seed_fase5.sql',                # datos fiscales de la empresa
    SCRIPTS / 'seed_fase6.sql',                # verificación de roles/usuarios
]


def cadena_conexion(base: str) -> str:
    load_dotenv(RAIZ / '.env')
    driver = os.environ.get('DB_DRIVER', 'ODBC Driver 18 for SQL Server')
    server = os.environ.get('DB_SERVER', 'localhost')
    if os.environ.get('DB_TRUSTED_CONNECTION', 'yes').lower() == 'yes':
        auth = 'Trusted_Connection=yes;'
    else:
        auth = f"UID={os.environ.get('DB_USERNAME', '')};PWD={os.environ.get('DB_PASSWORD', '')};"
    return f"DRIVER={{{driver}}};SERVER={server};DATABASE={base};{auth}TrustServerCertificate=yes;"


def leer(ruta: pathlib.Path) -> str:
    datos = ruta.read_bytes()
    for codificacion in ('utf-8-sig', 'cp1252'):
        try:
            return datos.decode(codificacion)
        except UnicodeDecodeError:
            continue
    raise UnicodeDecodeError(f"No se pudo leer {ruta}")


def ejecutar_script(cursor, ruta: pathlib.Path) -> None:
    lotes = re.split(r'^\s*GO\s*$', leer(ruta), flags=re.MULTILINE | re.IGNORECASE)
    for lote in lotes:
        if not lote.strip():
            continue
        cursor.execute(lote)
        while True:  # consumir todos los resultados del lote
            try:
                if cursor.description:
                    cursor.fetchall()
            except pyodbc.ProgrammingError:
                pass
            if not cursor.nextset():
                break
    print(f"  OK  {ruta.name}")


def main() -> None:
    conexion = pyodbc.connect(cadena_conexion('master'), autocommit=True)
    cursor = conexion.cursor()

    if '--reset' in sys.argv:
        print("Eliminando la base de datos AgenciaRenacer...")
        cursor.execute("""
            IF DB_ID('AgenciaRenacer') IS NOT NULL
            BEGIN
                ALTER DATABASE AgenciaRenacer SET SINGLE_USER WITH ROLLBACK IMMEDIATE;
                DROP DATABASE AgenciaRenacer;
            END
        """)

    print("Ejecutando scripts:")
    for ruta in ORDEN:
        ejecutar_script(cursor, ruta)

    cursor.execute("USE AgenciaRenacer")
    print("\nResumen:")
    for tabla in ('Rol', 'Usuario', 'Categoria', 'Producto', 'Cliente', 'Vehiculo',
                  'Movimiento', 'Factura', 'Pago_Cliente', 'Ruta_Diaria'):
        print(f"  {tabla:<22}{cursor.execute(f'SELECT COUNT(*) FROM {tabla}').fetchval()}")
    conexion.close()
    print("\nListo. Usuarios de prueba: admin/admin123, vendedor1/venta123, chofer1/chofer123, bodega1/bodega123")


if __name__ == '__main__':
    main()
