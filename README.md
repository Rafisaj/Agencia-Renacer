# Agencia Renacer — Sistema Web de Gestión

Sistema web para la gestión de una agencia de **envases retornables**: ventas,
facturación, inventario, clientes, abonos y rutas de reparto. Desarrollado como
proyecto de la clase de **Algoritmización y Estructuras de Datos (AED)** de la
Universidad Nacional de Ingeniería (UNI), Nicaragua.

Construido con **Flask (Python)** y **SQL Server**, siguiendo una arquitectura
por capas: `rutas → servicios → repositorios → modelos`.

---

## Características

- **Autenticación y roles** (Administrador, Vendedor, Chofer, Bodeguero) con control de acceso por módulo.
- **Ventas y facturación** con precios tomados del catálogo y manejo de dinero con precisión decimal.
- **Inventario (Kardex)** con control de stock y movimientos.
- **Clientes** con saldo de dinero, saldo de envases y registro de **abonos** (pagos).
- **Rutas de reparto** y asignación de choferes.
- **Reportes** de ventas y facturación con **formato de impresión profesional**.
- **Base de datos idempotente**: el script de creación se puede volver a correr sin romper nada.

## Tecnologías

| Área | Herramientas |
|---|---|
| Backend | Python 3.11, Flask 3, Jinja2 |
| Base de datos | SQL Server (Express), pyodbc, ODBC Driver 18 |
| Seguridad | Flask-Login, Flask-WTF (CSRF), hashing de contraseñas (Werkzeug) |
| Reportes | reportlab (PDF), openpyxl (Excel) |
| Pruebas | pytest |

## Estructura del proyecto

```
AED Proyecto/
├── Agencia Renacer/            # Aplicación Flask
│   ├── app/
│   │   ├── routes/             # Controladores (endpoints)
│   │   ├── services/           # Lógica de negocio
│   │   ├── repositories/       # Acceso a datos (SQL)
│   │   ├── models/             # Modelos
│   │   ├── templates/          # Vistas HTML (Jinja2)
│   │   ├── static/             # CSS, JS, imágenes (incluye el logo)
│   │   └── utils/              # Validadores y utilidades
│   ├── scripts/                # Scripts de BD y datos de prueba (seeds)
│   ├── tests/                  # Pruebas automáticas (pytest)
│   ├── run.py                  # Punto de entrada
│   ├── requirements.txt
│   └── .env.example            # Plantilla de configuración (copiar a .env)
├── SQLQueryBasedeDatos.sql     # Script completo de la base de datos
├── GUIA PRE-DEFENSA.md         # Guía de uso paso a paso
├── CAMBIOS.md                  # Bitácora de cambios
└── *.bat                       # Accesos rápidos (iniciar, detener, ver BD/código)
```

## Requisitos previos

- Python 3.11 o superior
- SQL Server (Express o superior) y SQL Server Management Studio (SSMS)
- ODBC Driver 18 for SQL Server

## Instalación y configuración

```bash
# 1. Entrar a la carpeta de la aplicación
cd "Agencia Renacer"

# 2. Crear y activar un entorno virtual
python -m venv venv
venv\Scripts\activate        # Windows

# 3. Instalar dependencias
pip install -r requirements.txt

# 4. Configurar las variables de entorno
copy .env.example .env       # Windows
#   Luego edita .env y genera una SECRET_KEY con:
#   python -c "import secrets; print(secrets.token_hex(32))"

# 5. Crear la base de datos
python scripts/crear_base_datos.py          # crea la BD
# python scripts/crear_base_datos.py --reset  # recrea desde cero
```

> **Nota de seguridad:** el archivo `.env` (que contiene la `SECRET_KEY` y la
> configuración de la base de datos) **no se incluye en el repositorio** —
> está en `.gitignore`. Solo se publica la plantilla `.env.example`.

## Cómo ejecutar

**Forma rápida (Windows):** doble clic en `Iniciar Agencia Renacer.bat`, que
enciende SQL Server, arranca la aplicación, espera a que el servidor responda y
abre el navegador en la página de inicio de sesión.

**Forma manual:**

```bash
cd "Agencia Renacer"
venv\Scripts\activate
python run.py
```

Luego abre `http://127.0.0.1:5000` en el navegador.

## Usuarios de prueba

| Usuario | Contraseña | Rol |
|---|---|---|
| `admin` | `admin123` | Administrador (acceso completo) |
| `vendedor1` | `venta123` | Vendedor |
| `chofer1` | `chofer123` | Chofer |
| `bodega1` | `bodega123` | Bodeguero |

> Son cuentas de **demostración** generadas por los scripts de datos de prueba.
> En un entorno real deben cambiarse.

## Pruebas

```bash
cd "Agencia Renacer"
pytest
```

## Autor

## Desarrolladores

* **José Onell Guerrero Salazar** — [GitHub](https://github.com/Rafisaj)
* **Mateo Rigoberto Pérez Meza** — [GitHub](https://github.com/mattprrz)

*Proyecto académico desarrollado para la asignatura de Algoritmización y Estructuras de Datos (AED) — Universidad Nacional de Ingeniería (UNI).*
