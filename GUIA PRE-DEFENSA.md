# Guía para la pre-defensa — Agencia Renacer

Todo lo necesario para iniciar el sistema, mostrar la base de datos y el código.
Ya está todo instalado en esta PC (disco D). Solo sigue estos pasos.

---

## 1. Iniciar TODO (un solo clic)

En el **Escritorio** haz doble clic en **`Agencia Renacer - INICIAR`**.
(También está en la carpeta del proyecto como `Iniciar Agencia Renacer.bat`.)

Eso hace, en orden:
1. Enciende **SQL Server** → saldrá una ventana de permisos de Windows: dale **Sí**.
2. Arranca la **aplicación web** (se abre una ventana negra llamada *SERVIDOR*).
3. Espera a que esté lista y **abre el navegador** en la página de inicio de sesión.

**IMPORTANTE:** no cierres la ventana negra del **SERVIDOR** durante la defensa; es la que mantiene la página encendida.

### Entrar al sistema
En la página de login usa:

| Usuario | Contraseña | Rol |
|---|---|---|
| **admin** | **admin123** | Administrador (ve todo) |
| vendedor1 | venta123 | Vendedor |
| chofer1 | chofer123 | Chofer |
| bodega1 | bodega123 | Bodeguero |

Para la defensa entra con **admin** (tiene acceso a todos los módulos).

---

## 2. Si te dicen: "muestra la base de datos"

Doble clic en **`Ver base de datos en SSMS.bat`** (en la carpeta del proyecto).
Abre **SQL Server Management Studio** ya conectado a la base `AgenciaRenacer`.

Si te pide conectar manualmente, usa:
- **Server name:** `localhost`
- **Authentication:** Windows Authentication
- Marca **Trust server certificate** → Connect

Para mostrar las tablas: en el panel izquierdo abre
**Databases → AgenciaRenacer → Tables**.
Clic derecho en una tabla → **Select Top 1000 Rows** para ver sus datos.

**Consulta rápida para enseñar datos** (botón *New Query* y pégala):
```sql
USE AgenciaRenacer;
SELECT u.nombre_usuario, u.nombre_completo, r.nombre_rol
FROM Usuario u JOIN Rol r ON r.id_rol = u.id_rol;

SELECT codigo, nombre, precio_venta, stock_bodega FROM Producto;
SELECT nombre_comercial, saldo_dinero, saldo_envases FROM Cliente;
```
El script completo de la base está en el archivo **`SQLQueryBasedeDatos.sql`** (carpeta del proyecto),
y la estructura también se explica sola: tablas de Rol, Usuario, Producto, Cliente, Vehículo,
Movimiento, Factura, Kardex, Pago_Cliente y las de rutas del chofer.

---

## 3. Si te dicen: "muestra el código"

Doble clic en **`Ver codigo en VS Code.bat`**.
Abre **Visual Studio Code** con todo el proyecto.

Estructura para explicar (carpeta `app`):
- **`app/routes/`** — recibe las peticiones de cada módulo (ventas, clientes, productos, chofer…).
- **`app/services/`** — la lógica de negocio (ej. `venta_service.py`: cómo se procesa una venta).
- **`app/repositories/`** — las consultas SQL a la base.
- **`app/templates/`** — las páginas HTML.
- **`app/static/`** — CSS, JavaScript e imágenes (logo).
- **`run.py`** — el que arranca el servidor.
- **`scripts/`** — los scripts para crear la base de datos.

Arquitectura: **rutas → servicios → repositorios → base de datos** (cada capa con su responsabilidad).
Tecnologías: **Python + Flask**, **SQL Server**, HTML/CSS/JavaScript con **Bootstrap**.

---

## 4. Recorrido sugerido para enseñar la app (entrando como admin)

1. **Dashboard** — métricas: ventas del día, clientes, stock crítico, envases en calle.
2. **Nueva Venta** — elige un cliente y un producto; muestra cómo calcula IVA 15% y descuenta stock.
3. **Clientes** — ficha de un cliente, su saldo y el botón de **abono** (pago de deuda).
4. **Productos** — catálogo y stock.
5. **Facturas** — ver/imprimir una factura; con admin puedes **anular** (revierte stock y saldos).
6. **Reportes → Ventas** — botón **Imprimir Reporte Formal** (formato fiscal profesional).
7. **Módulo del chofer** — entra con `chofer1` para mostrar rutas y entregas.

---

## 5. Al terminar

1. Cierra la ventana negra del **SERVIDOR** (eso apaga la app).
2. Doble clic en **`Detener todo.bat`** (apaga SQL Server para no consumir recursos) → acepta el permiso.

---

## 6. Si algo falla

- **El navegador dice "no se puede conectar":** espera unos segundos y refresca (F5); el servidor tarda en arrancar.
- **No carga nada / error de base de datos:** asegúrate de que SQL Server esté encendido (ejecuta `Ver base de datos en SSMS.bat`, eso lo enciende).
- **Quiero empezar con la base limpia (datos de ejemplo de cero):** abre una terminal en la carpeta `Agencia Renacer` y corre:
  ```
  venv\Scripts\python.exe scripts\crear_base_datos.py --reset
  ```
- **El puerto 5000 está ocupado:** cierra ventanas de servidor viejas (o ejecuta `Detener todo.bat`) y vuelve a iniciar.

Usuario de prueba principal: **admin / admin123**.
